from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import mimetypes
import re
import secrets
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl

from aiogram import Bot
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from bot.access import get_hr_access
from bot.config import BRANCHES, Settings, get_branch
from bot.database import Database
from bot.exporter import export_applications_to_excel
from bot.locales import get_list, t
from bot.notifications import (
    dispatch_application_to_hr,
    notify_applicant_status,
    sync_hr_group_card,
)
from bot.survey import SURVEY_STEPS, calculate_age, validate_birth_date, validate_phone

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"


class LoginPayload(BaseModel):
    password: str


class TelegramAuthPayload(BaseModel):
    init_data: str


class UpdateApplicationPayload(BaseModel):
    status: str | None = None
    hr_notes: str | None = None
    reviewer: str | None = None


class ModePayload(BaseModel):
    mode: str


@dataclass(frozen=True)
class HRSession:
    is_super: bool
    is_owner: bool
    branch_id: str | None
    reviewer: str


def _sign_session(session: HRSession, secret: str) -> str:
    payload = json.dumps(
        {"s": session.is_super, "o": session.is_owner, "b": session.branch_id, "r": session.reviewer},
        separators=(",", ":"),
    ).encode("utf-8")
    b64 = base64.urlsafe_b64encode(payload).decode("ascii")
    sig = hmac.new(secret.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def _verify_session(token: str, secret: str) -> HRSession | None:
    if not token or "." not in token:
        return None
    b64, sig = token.rsplit(".", 1)
    expected = hmac.new(secret.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(b64.encode("ascii")).decode("utf-8"))
        return HRSession(
            is_super=bool(data.get("s")),
            is_owner=bool(data.get("o")),
            branch_id=data.get("b"),
            reviewer=str(data.get("r") or "HR"),
        )
    except Exception:
        return None


def verify_telegram_init_data(init_data: str, bot_token: str) -> dict[str, Any] | None:
    if not init_data or not bot_token:
        return None
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    computed_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(computed_hash, received_hash):
        return None

    user_raw = pairs.get("user")
    if not user_raw:
        return None
    try:
        return json.loads(user_raw)
    except ValueError:
        return None


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)


def create_web_app(
    db: Database,
    settings: Settings,
    bot: Bot | None = None,
) -> FastAPI:
    app = FastAPI(title="Intellect Uz & Sirius HR Platform", docs_url="/api/docs")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    signing_secret = f"{settings.hr_dashboard_password}::{settings.bot_token or 'local'}"

    async def require_hr_session(
        x_hr_token: str | None = Header(default=None, alias="X-HR-Token"),
        token: str | None = Query(default=None),
    ) -> HRSession:
        supplied = x_hr_token or token or ""
        session = _verify_session(supplied, signing_secret)
        if not session:
            raise HTTPException(status_code=401, detail="Unauthorized")
        return session

    @app.get("/", response_class=HTMLResponse)
    async def miniapp_page() -> HTMLResponse:
        html_path = STATIC_DIR / "miniapp.html"
        return HTMLResponse(html_path.read_text(encoding="utf-8"))

    @app.get("/hr", response_class=HTMLResponse)
    async def hr_dashboard_page() -> HTMLResponse:
        html_path = STATIC_DIR / "hr.html"
        return HTMLResponse(html_path.read_text(encoding="utf-8"))

    @app.get("/api/config")
    async def get_public_config() -> dict[str, Any]:
        mode = await db.get_setting("application_mode", settings.default_application_mode)
        branches_payload = [
            {
                "id": b.id,
                "type": b.type,
                "icon": b.icon,
                "name_uz": b.name_uz,
                "name_ru": b.name_ru,
                "short_uz": b.short_uz,
                "short_ru": b.short_ru,
                "location_uz": b.location_uz,
                "location_ru": b.location_ru,
            }
            for b in BRANCHES
        ]

        steps_payload = []
        for idx, step in enumerate(SURVEY_STEPS, start=1):
            options_uz: list[str] = get_list("uz", step.options_key) if step.options_key else []
            options_ru: list[str] = get_list("ru", step.options_key) if step.options_key else []

            steps_payload.append(
                {
                    "number": idx,
                    "key": step.key,
                    "input_type": step.input_type,
                    "label_uz": step.label_uz,
                    "label_ru": step.label_ru,
                    "prompt_uz": _strip_html(t("uz", step.text_key, branch="{branch}")),
                    "prompt_ru": _strip_html(t("ru", step.text_key, branch="{branch}")),
                    "options_uz": options_uz,
                    "options_ru": options_ru,
                    "min_len": step.min_len,
                }
            )

        return {
            "application_mode": mode,
            "branches": branches_payload,
            "steps": steps_payload,
        }

    @app.post("/api/applications")
    async def submit_application(
        branch_id: str = Form(...),
        language: str = Form("uz"),
        answers_json: str = Form(...),
        telegram_user_id: int = Form(0),
        telegram_username: str = Form(""),
        voice_duration: int = Form(0),
        voice_file: UploadFile | None = File(default=None),
        photo_file: UploadFile | None = File(default=None),
    ) -> dict[str, Any]:
        branch = get_branch(branch_id)
        if not branch:
            raise HTTPException(status_code=400, detail="Invalid branch_id")

        lang = "ru" if language == "ru" else "uz"
        try:
            answers: dict[str, Any] = json.loads(answers_json)
            if not isinstance(answers, dict):
                raise ValueError
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid answers_json")

        raw_phone = str(answers.get("phone", "")).strip()
        validated_phone = validate_phone(raw_phone)
        if not validated_phone:
            raise HTTPException(status_code=400, detail="Invalid phone number")
        answers["phone"] = validated_phone

        raw_dob = str(answers.get("birth_date", "")).strip()
        validated_dob = validate_birth_date(raw_dob)
        if not validated_dob:
            raise HTTPException(status_code=400, detail="Invalid birth date (use DD.MM.YYYY)")
        answers["birth_date"] = validated_dob

        if len(str(answers.get("full_name", "")).strip()) < 3:
            raise HTTPException(status_code=400, detail="Full name is required")
        if len(str(answers.get("position", "")).strip()) < 2:
            raise HTTPException(status_code=400, detail="Position is required")

        voice_local_path: str | None = None
        if voice_file is not None:
            content = await voice_file.read()
            if content:
                if len(content) > 10 * 1024 * 1024:
                    raise HTTPException(status_code=400, detail="Voice file is too large (max 10MB)")
                settings.uploads_dir.mkdir(parents=True, exist_ok=True)
                ext = Path(voice_file.filename or "voice.webm").suffix.lower()
                if ext not in (".webm", ".ogg", ".oga", ".mp4", ".m4a", ".mp3", ".wav"):
                    ext = ".webm"
                filename = f"voice_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(4)}{ext}"
                target = settings.uploads_dir / filename
                target.write_bytes(content)
                voice_local_path = str(target)
                answers["voice_duration"] = voice_duration
                answers["family_voice"] = f"Voice ({voice_duration}s)"

        photo_local_path: str | None = None
        if photo_file is not None:
            photo_bytes = await photo_file.read()
            if photo_bytes:
                if len(photo_bytes) > 10 * 1024 * 1024:
                    raise HTTPException(status_code=400, detail="Photo is too large (max 10MB)")
                settings.photos_dir.mkdir(parents=True, exist_ok=True)
                ext = Path(photo_file.filename or "photo.jpg").suffix.lower()
                if ext not in (".jpg", ".jpeg", ".png", ".webp", ".heic"):
                    ext = ".jpg"
                filename = f"photo_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(4)}{ext}"
                target = settings.photos_dir / filename
                target.write_bytes(photo_bytes)
                photo_local_path = str(target)
                answers["photo"] = "Photo"

        app_id = await db.create_application(
            user_id=telegram_user_id,
            username=telegram_username.lstrip("@") or None,
            language=lang,
            branch_id=branch.id,
            answers=answers,
            voice_file_id=None,
            voice_local_path=voice_local_path,
            voice_duration=voice_duration,
            photo_file_id=None,
            photo_local_path=photo_local_path,
            source="miniapp",
        )

        created_app = await db.get_application(app_id)
        if created_app:
            await dispatch_application_to_hr(bot, db, settings, created_app)

            if bot is not None and telegram_user_id:
                try:
                    await bot.send_message(
                        chat_id=telegram_user_id,
                        text=t(
                            lang,
                            "submitted_success",
                            app_id=app_id,
                            branch=branch.get_name(lang),
                            position=answers.get("position", ""),
                        ),
                    )
                except Exception as exc:
                    logger.warning("Could not DM miniapp confirmation to %s: %s", telegram_user_id, exc)

        return {
            "ok": True,
            "id": app_id,
            "branch": branch.get_name(lang),
            "position": answers.get("position", ""),
        }

    @app.post("/api/hr/login")
    async def hr_login(payload: LoginPayload) -> dict[str, Any]:
        if not hmac.compare_digest(payload.password, settings.hr_dashboard_password):
            raise HTTPException(status_code=401, detail="Invalid password")
        session = HRSession(is_super=True, is_owner=True, branch_id=None, reviewer="HR Web")
        return {
            "ok": True,
            "token": _sign_session(session, signing_secret),
            "reviewer": session.reviewer,
            "is_super": True,
            "is_owner": True,
            "branch_id": None,
        }

    @app.post("/api/hr/telegram-auth")
    async def hr_telegram_auth(payload: TelegramAuthPayload) -> dict[str, Any]:
        user = verify_telegram_init_data(payload.init_data, settings.bot_token)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid Telegram initData")
        user_id = int(user.get("id", 0))
        access = await get_hr_access(user_id, db, settings)
        if not access.is_hr:
            raise HTTPException(status_code=403, detail="Not authorized as HR")

        reviewer = f"@{user['username']}" if user.get("username") else (user.get("first_name") or str(user_id))
        session = HRSession(
            is_super=access.is_super,
            is_owner=access.is_owner,
            branch_id=access.branch_id,
            reviewer=reviewer,
        )
        return {
            "ok": True,
            "token": _sign_session(session, signing_secret),
            "reviewer": reviewer,
            "is_super": session.is_super,
            "is_owner": session.is_owner,
            "branch_id": session.branch_id,
        }

    @app.get("/api/hr/stats")
    async def hr_stats(session: HRSession = Depends(require_hr_session)) -> dict[str, Any]:
        stats = await db.get_stats(branch_id=session.branch_id)
        mode = await db.get_setting("application_mode", settings.default_application_mode)
        branch = get_branch(session.branch_id) if session.branch_id else None
        return {
            **stats,
            "application_mode": mode,
            "is_super": session.is_super,
            "is_owner": session.is_owner,
            "branch_id": session.branch_id,
            "branch_name": branch.short_uz if branch else None,
        }

    @app.get("/api/hr/applications")
    async def hr_list_applications(
        session: HRSession = Depends(require_hr_session),
        branch_id: str | None = Query(default=None),
        status: str | None = Query(default=None),
        q: str | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        effective_branch = session.branch_id if session.branch_id else (branch_id or None)
        apps = await db.list_applications(
            branch_id=effective_branch,
            status=status or None,
            search=q,
            limit=limit,
            offset=offset,
        )
        enriched = []
        for item in apps:
            branch = get_branch(item["branch_id"])
            enriched.append(
                {
                    **item,
                    "branch_name_uz": branch.name_uz if branch else item["branch_id"],
                    "branch_short_uz": branch.short_uz if branch else item["branch_id"],
                    "branch_icon": branch.icon if branch else "•",
                    "age": calculate_age(item["answers"].get("birth_date")),
                    "has_voice": bool(item.get("voice_local_path") or item.get("voice_file_id")),
                    "has_photo": bool(item.get("photo_local_path") or item.get("photo_file_id")),
                }
            )
        return {"items": enriched, "count": len(enriched)}

    @app.patch("/api/hr/applications/{app_id}")
    async def hr_update_application(
        app_id: int,
        payload: UpdateApplicationPayload,
        session: HRSession = Depends(require_hr_session),
    ) -> dict[str, Any]:
        old_app = await db.get_application(app_id)
        if not old_app:
            raise HTTPException(status_code=404, detail="Application not found")
        if session.branch_id and old_app["branch_id"] != session.branch_id:
            raise HTTPException(status_code=403, detail="Forbidden for this branch")

        valid_statuses = {"new", "reviewed", "interview", "reserve", "hired", "rejected"}
        if payload.status is not None and payload.status not in valid_statuses:
            raise HTTPException(status_code=400, detail="Invalid status")

        updated = await db.update_application(
            app_id,
            status=payload.status,
            hr_notes=payload.hr_notes,
            reviewed_by=payload.reviewer or session.reviewer,
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Application not found")

        await sync_hr_group_card(bot, updated)
        if payload.status and payload.status != old_app["status"]:
            await notify_applicant_status(bot, settings, updated, payload.status)

        return {"ok": True, "item": updated}

    @app.get("/api/hr/applications/{app_id}/voice")
    async def hr_get_voice(
        app_id: int,
        session: HRSession = Depends(require_hr_session),
    ) -> Response:
        item = await db.get_application(app_id)
        if not item:
            raise HTTPException(status_code=404, detail="Application not found")
        if session.branch_id and item["branch_id"] != session.branch_id:
            raise HTTPException(status_code=403, detail="Forbidden for this branch")

        local_path = item.get("voice_local_path")
        if local_path and Path(local_path).exists():
            media_type, _ = mimetypes.guess_type(local_path)
            return FileResponse(local_path, media_type=media_type or "audio/webm")

        if bot is not None and item.get("voice_file_id"):
            tg_file = await bot.get_file(item["voice_file_id"])
            buf = await bot.download_file(tg_file.file_path)
            if buf is not None:
                return StreamingResponse(buf, media_type="audio/ogg")

        raise HTTPException(status_code=404, detail="Voice message not available")

    @app.get("/api/hr/applications/{app_id}/photo")
    async def hr_get_photo(
        app_id: int,
        session: HRSession = Depends(require_hr_session),
    ) -> Response:
        item = await db.get_application(app_id)
        if not item:
            raise HTTPException(status_code=404, detail="Application not found")
        if session.branch_id and item["branch_id"] != session.branch_id:
            raise HTTPException(status_code=403, detail="Forbidden for this branch")

        local_path = item.get("photo_local_path")
        if local_path and Path(local_path).exists():
            media_type, _ = mimetypes.guess_type(local_path)
            return FileResponse(local_path, media_type=media_type or "image/jpeg")

        if bot is not None and item.get("photo_file_id"):
            tg_file = await bot.get_file(item["photo_file_id"])
            buf = await bot.download_file(tg_file.file_path)
            if buf is not None:
                return StreamingResponse(buf, media_type="image/jpeg")

        raise HTTPException(status_code=404, detail="Photo not available")

    @app.put("/api/hr/settings/mode")
    async def hr_set_mode(
        payload: ModePayload,
        session: HRSession = Depends(require_hr_session),
    ) -> dict[str, Any]:
        if not session.is_owner:
            raise HTTPException(status_code=403, detail="Owner only")
        if payload.mode not in ("modern", "traditional"):
            raise HTTPException(status_code=400, detail="Mode must be modern or traditional")
        await db.set_setting("application_mode", payload.mode)
        return {"ok": True, "mode": payload.mode}

    @app.get("/api/hr/export")
    async def hr_export_excel(
        session: HRSession = Depends(require_hr_session),
        branch_id: str | None = Query(default=None),
        status: str | None = Query(default=None),
    ) -> Response:
        effective_branch = session.branch_id if session.branch_id else (branch_id or None)
        apps = await db.get_all_for_export(branch_id=effective_branch, status=status or None)
        content = export_applications_to_excel(apps, lang="uz")
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        suffix = effective_branch or "all"
        filename = f"intellect_hr_{suffix}_{stamp}.xlsx"
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return app
