from __future__ import annotations

import asyncio
import json
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from bot.config import BRANCHES, Settings, get_branch
from bot.database import Database
from bot.exporter import export_applications_to_excel
from bot.locales import LOCALES
from bot.survey import (
    SURVEY_STEPS,
    TOTAL_STEPS,
    calculate_age,
    format_hr_card,
    format_review_message,
    format_step_prompt,
    validate_birth_date,
    validate_phone,
)
from web.app import create_web_app, verify_telegram_init_data


def _sample_answers() -> dict[str, object]:
    return {
        "position": "🇬🇧 Ingliz tili / IELTS o'qituvchisi",
        "why_branch": "Intellect_uz Farg'onadagi eng kuchli markaz",
        "full_name": "Karimov <Aziz> & Co",
        "phone": "+998901234567",
        "address": "Farg'ona shahar",
        "birth_date": "15.05.1998",
        "experience": "2 yil ingliz tili o'qituvchisi",
        "marital_status": "👤 Turmush qurmaganman",
        "family_voice": "Voice (42s)",
        "voice_file_id": "AwACAgIAAxkBAAIB",
        "voice_duration": 42,
        "russian_level": "🟡 O'rtacha (B1–B2)",
        "english_level": "🔵 Yuqori (C1–C2 / IELTS 7.0+)",
        "reference_consent": "✅ Ha, roziman",
        "reference_contact": "Sardorbek, +998901112233",
        "work_duration": "2–3 yil",
        "overtime": "🤝 Ba'zan, zarurat bo'lsa",
        "health": "✅ Yo'q, sog'ligim yaxshi",
        "why_late": "Intizom yetishmasligi",
        "why_steal": "Mas'uliyatsizlik va tarbiya",
        "good_vs_bad_workers": "Motivatsiya va mas'uliyat darajasi",
        "prev_salary": "5 000 000 so'm",
        "expected_salary": "7 000 000 so'm",
        "courses": "IELTS 8.0, TESOL",
    }


def test_locales_parity() -> None:
    uz_keys = set(LOCALES["uz"].keys())
    ru_keys = set(LOCALES["ru"].keys())
    assert uz_keys == ru_keys, f"Locale key mismatch: {uz_keys ^ ru_keys}"


def test_branches_and_adaptive_prompts() -> None:
    assert len(BRANCHES) == 5
    school = get_branch("sirius_edu_city")
    center = get_branch("intellect_fergana_city")
    assert school is not None and school.type == "school"
    assert center is not None and center.type == "center"

    for branch in (school, center):
        for lang in ("uz", "ru"):
            for idx in range(TOTAL_STEPS):
                prompt = format_step_prompt(idx, lang, branch)
                assert prompt.strip()

    assert SURVEY_STEPS[0].input_type == "text"
    assert SURVEY_STEPS[0].get_options("uz", school) == []
    assert "Sirius Edu City" in format_step_prompt(1, "uz", school)
    assert "Intellect_uz" in format_step_prompt(1, "ru", center)


def test_validators() -> None:
    assert validate_phone("+998 90 123-45-67") == "+998901234567"
    assert validate_phone("901234567") == "+998901234567"
    assert validate_phone("998901234567") == "+998901234567"
    assert validate_phone("abc") is None

    assert validate_birth_date("01.01.2000") == "01.01.2000"
    assert validate_birth_date("01/01/2000") == "01.01.2000"
    assert validate_birth_date("32.13.2000") is None
    assert validate_birth_date("01.01.2025") is None
    assert calculate_age("01.01.2000") is not None


def test_database_and_excel_export(tmp_path: Path) -> None:
    async def _run() -> None:
        db = Database(tmp_path / "test_hr.db")
        await db.connect()
        try:
            sample_answers = _sample_answers()
            app_id = await db.create_application(
                user_id=777001,
                username="aziz_dev",
                language="uz",
                branch_id="intellect_fergana_city",
                answers=sample_answers,
                voice_file_id="AwACAgIAAxkBAAIB",
                voice_duration=42,
            )
            assert app_id == 1

            app = await db.get_application(app_id)
            assert app is not None
            assert app["status"] == "new"

            branch = get_branch("intellect_fergana_city")
            assert branch is not None
            review = format_review_message(sample_answers, branch, "uz")
            assert "&lt;Aziz&gt;" in review
            card = format_hr_card(app, lang="uz")
            assert "&lt;Aziz&gt;" in card

            updated = await db.update_application(
                app_id,
                status="reserve",
                hr_notes="Strong IELTS score",
                reviewed_by="@hr_manager",
            )
            assert updated is not None and updated["status"] == "reserve"
            assert updated["hr_notes"] == "Strong IELTS score"

            await db.set_setting("application_mode", "modern")
            assert await db.get_setting("application_mode") == "modern"

            all_apps = await db.get_all_for_export()
            xlsx_bytes = export_applications_to_excel(all_apps, lang="uz")
            wb = load_workbook(BytesIO(xlsx_bytes))
            ws = wb.active
            assert ws.max_row == 2
            assert ws.cell(row=2, column=1).value == 1
        finally:
            await db.close()

    asyncio.run(_run())


def test_web_miniapp_and_hr_api(tmp_path: Path) -> None:
    db = Database(tmp_path / "web_test.db")
    asyncio.run(db.connect())
    settings = Settings(
        BOT_TOKEN="",
        DB_PATH=tmp_path / "web_test.db",
        UPLOADS_DIR=tmp_path / "voices",
        HR_DASHBOARD_PASSWORD="secret",
    )
    app = create_web_app(db=db, settings=settings, bot=None)

    try:
        with TestClient(app) as client:
            # Pages render
            assert client.get("/").status_code == 200
            assert client.get("/hr").status_code == 200

            # Public config
            cfg = client.get("/api/config").json()
            assert len(cfg["branches"]) == 5
            assert len(cfg["steps"]) == TOTAL_STEPS

            # Submit application with voice blob
            answers = _sample_answers()
            res = client.post(
                "/api/applications",
                data={
                    "branch_id": "sirius_edu_city",
                    "language": "uz",
                    "answers_json": json.dumps(answers),
                    "voice_duration": "18",
                },
                files={"voice_file": ("family.webm", b"fake-audio-bytes", "audio/webm")},
            )
            assert res.status_code == 200
            created = res.json()
            assert created["ok"] is True
            app_id = created["id"]

            # Unauthorized HR request fails
            assert client.get("/api/hr/stats").status_code == 401

            # Login to HR dashboard
            login_res = client.post("/api/hr/login", json={"password": "secret"})
            assert login_res.status_code == 200
            token = login_res.json()["token"]
            headers = {"X-HR-Token": token}

            # List & search
            list_res = client.get("/api/hr/applications?q=Karimov", headers=headers)
            assert list_res.status_code == 200
            items = list_res.json()["items"]
            assert len(items) == 1
            assert items[0]["has_voice"] is True

            # Voice playback endpoint
            voice_res = client.get(f"/api/hr/applications/{app_id}/voice", headers=headers)
            assert voice_res.status_code == 200
            assert voice_res.content == b"fake-audio-bytes"

            # Mode switch endpoint
            mode_res = client.put("/api/hr/settings/mode", json={"mode": "modern"}, headers=headers)
            assert mode_res.status_code == 200
            assert client.get("/api/config").json()["application_mode"] == "modern"

            # Update status & HR notes
            patch_res = client.patch(
                f"/api/hr/applications/{app_id}",
                json={"status": "interview", "hr_notes": "Call Tuesday"},
                headers=headers,
            )
            assert patch_res.status_code == 200
            assert patch_res.json()["item"]["status"] == "interview"

            # Excel export
            export_res = client.get("/api/hr/export", headers=headers)
            assert export_res.status_code == 200
            assert len(export_res.content) > 100
    finally:
        asyncio.run(db.close())


def test_telegram_init_data_verification() -> None:
    import hashlib
    import hmac
    from urllib.parse import urlencode

    bot_token = "123456:TEST_TOKEN"
    user_json = json.dumps({"id": 7710459578, "first_name": "HR", "username": "hr_admin"})
    params = {"auth_date": "1700000000", "query_id": "AAE123", "user": user_json}
    check_str = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    params["hash"] = hmac.new(secret, check_str.encode(), hashlib.sha256).hexdigest()

    init_data = urlencode(params)
    verified = verify_telegram_init_data(init_data, bot_token)
    assert verified is not None
    assert verified["id"] == 7710459578
    assert verify_telegram_init_data(init_data, "wrong_token") is None


def test_branch_hr_invite_and_isolation(tmp_path: Path) -> None:
    import hashlib
    import hmac
    from urllib.parse import urlencode

    bot_token = "123456:TEST_TOKEN"
    db = Database(tmp_path / "branch_iso.db")
    asyncio.run(db.connect())
    settings = Settings(
        BOT_TOKEN=bot_token,
        HR_ADMIN_IDS=[111],
        DB_PATH=tmp_path / "branch_iso.db",
        UPLOADS_DIR=tmp_path / "voices",
        HR_DASHBOARD_PASSWORD="secret",
    )
    app = create_web_app(db=db, settings=settings, bot=None)

    async def _seed() -> None:
        ans = _sample_answers()
        await db.create_application(
            user_id=10, username="u1", language="uz", branch_id="sirius_edu_city", answers=ans
        )
        await db.create_application(
            user_id=20, username="u2", language="uz", branch_id="intellect_kokand", answers=ans
        )
        await db.create_hr_invite(token="tok123", branch_id="sirius_edu_city", created_by=111)
        consumed = await db.consume_hr_invite(token="tok123", user_id=222, full_name="Sirius HR", username="sirius_hr")
        assert consumed is not None
        # One-time invite cannot be reused
        assert await db.consume_hr_invite(token="tok123", user_id=333, full_name="Other", username="other") is None

    asyncio.run(_seed())

    def _make_init_data(uid: int, uname: str) -> str:
        params = {
            "auth_date": "1700000000",
            "user": json.dumps({"id": uid, "first_name": uname, "username": uname}),
        }
        check_str = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
        secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
        params["hash"] = hmac.new(secret, check_str.encode(), hashlib.sha256).hexdigest()
        return urlencode(params)

    try:
        with TestClient(app) as client:
            # Random user (999) is rejected
            r_unauth = client.post("/api/hr/telegram-auth", json={"init_data": _make_init_data(999, "random")})
            assert r_unauth.status_code == 403

            # Branch HR (222) gets scoped token for sirius_edu_city ONLY
            r_branch = client.post("/api/hr/telegram-auth", json={"init_data": _make_init_data(222, "sirius_hr")})
            assert r_branch.status_code == 200
            b_data = r_branch.json()
            assert b_data["is_super"] is False
            assert b_data["branch_id"] == "sirius_edu_city"
            b_headers = {"X-HR-Token": b_data["token"]}

            # Even if they try to query intellect_kokand, they ONLY see sirius_edu_city
            apps = client.get("/api/hr/applications?branch_id=intellect_kokand", headers=b_headers).json()["items"]
            assert len(apps) == 1
            assert apps[0]["branch_id"] == "sirius_edu_city"

            # Branch HR cannot change global bot mode
            assert client.put("/api/hr/settings/mode", json={"mode": "traditional"}, headers=b_headers).status_code == 403
    finally:
        asyncio.run(db.close())
