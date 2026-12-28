from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from aiogram import Bot
from aiogram.types import FSInputFile

from bot.config import Settings, get_branch
from bot.database import Database
from bot.keyboards import hr_application_keyboard
from bot.locales import t
from bot.survey import format_hr_card

logger = logging.getLogger(__name__)


async def dispatch_application_to_hr(
    bot: Bot | None,
    db: Database,
    settings: Settings,
    app: dict[str, Any],
) -> None:
    if bot is None:
        return

    card_text = format_hr_card(app, lang="uz")
    markup = hr_application_keyboard(app["id"], app["status"])
    target_group = settings.get_target_group_id(app["branch_id"])

    recipients: list[int] = [target_group] if target_group else list(settings.hr_admin_ids)
    for chat_id in recipients:
        try:
            sent = await bot.send_message(chat_id=chat_id, text=card_text, reply_markup=markup)
            if target_group and chat_id == target_group:
                await db.set_hr_message_ref(app["id"], chat_id, sent.message_id)

            media_caption = f"Ariza #{app['id']} — {app['full_name']} ({app['phone']})"
            if app.get("photo_file_id"):
                await bot.send_photo(
                    chat_id=chat_id,
                    photo=app["photo_file_id"],
                    caption=media_caption,
                    reply_to_message_id=sent.message_id,
                )
            elif app.get("photo_local_path") and Path(app["photo_local_path"]).exists():
                await bot.send_photo(
                    chat_id=chat_id,
                    photo=FSInputFile(app["photo_local_path"]),
                    caption=media_caption,
                    reply_to_message_id=sent.message_id,
                )

            if app.get("voice_file_id"):
                await bot.send_voice(
                    chat_id=chat_id,
                    voice=app["voice_file_id"],
                    caption=media_caption,
                    reply_to_message_id=sent.message_id,
                )
            elif app.get("voice_local_path") and Path(app["voice_local_path"]).exists():
                audio_file = FSInputFile(app["voice_local_path"])
                try:
                    await bot.send_voice(
                        chat_id=chat_id,
                        voice=audio_file,
                        caption=media_caption,
                        reply_to_message_id=sent.message_id,
                    )
                except Exception:
                    await bot.send_audio(
                        chat_id=chat_id,
                        audio=audio_file,
                        caption=media_caption,
                        reply_to_message_id=sent.message_id,
                    )
        except Exception as exc:
            logger.error("Failed to send application #%s to chat %s: %s", app["id"], chat_id, exc)


async def sync_hr_group_card(bot: Bot | None, app: dict[str, Any]) -> None:
    if bot is None:
        return
    if not app.get("hr_chat_id") or not app.get("hr_message_id"):
        return
    try:
        await bot.edit_message_text(
            chat_id=app["hr_chat_id"],
            message_id=app["hr_message_id"],
            text=format_hr_card(app, lang="uz"),
            reply_markup=hr_application_keyboard(app["id"], app["status"]),
        )
    except Exception:
        pass


async def notify_applicant_status(
    bot: Bot | None,
    settings: Settings,
    app: dict[str, Any],
    new_status: str,
) -> None:
    if bot is None or not settings.notify_applicant_on_status_change:
        return
    if not app.get("user_id"):
        return

    key_map = {
        "interview": "notify_interview",
        "hired": "notify_hired",
        "rejected": "notify_rejected",
    }
    text_key = key_map.get(new_status)
    if not text_key:
        return

    lang = app.get("language", "uz")
    branch = get_branch(app["branch_id"])
    branch_name = branch.get_name(lang) if branch else app["branch_id"]

    try:
        await bot.send_message(
            chat_id=app["user_id"],
            text=t(lang, text_key, app_id=app["id"], branch=branch_name),
        )
    except Exception as exc:
        logger.warning("Could not notify applicant %s for app #%s: %s", app["user_id"], app["id"], exc)
