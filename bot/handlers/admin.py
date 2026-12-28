from __future__ import annotations

import logging
import secrets
from datetime import datetime
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message

from bot.access import HRAccess, get_hr_access, sync_user_commands
from bot.config import BRANCHES, Settings, get_branch
from bot.database import Database
from bot.exporter import export_applications_to_excel
from bot.keyboards import (
    admin_applications_keyboard,
    admin_branches_keyboard,
    admin_detail_keyboard,
    admin_hr_access_keyboard,
    admin_main_keyboard,
    admin_mode_keyboard,
    hr_application_keyboard,
)
from bot.locales import t
from bot.notifications import notify_applicant_status, sync_hr_group_card
from bot.survey import format_hr_card

logger = logging.getLogger(__name__)
router = Router(name="admin")

PAGE_SIZE = 8


def _reviewer_label(callback: CallbackQuery) -> str:
    user = callback.from_user
    if user.username:
        return f"@{user.username}"
    return user.full_name or str(user.id)


async def _render_admin_menu(db: Database, settings: Settings, access: HRAccess) -> tuple[str, str]:
    stats = await db.get_stats(branch_id=access.branch_id)
    by_status = stats["by_status"]
    mode = await db.get_setting("application_mode", settings.default_application_mode)

    if access.branch_id:
        branch = get_branch(access.branch_id)
        scope_line = branch.name_uz if branch else access.branch_id
    else:
        scope_line = "Barcha filiallar (Super Admin)"

    text = (
        "<b>HR ADMIN PANELI</b>\n"
        f"{scope_line}\n"
        "────────────────────\n\n"
        f"Jami arizalar: <b>{stats['total']}</b>\n"
        f"Yangi: <b>{by_status.get('new', 0)}</b>  ·  "
        f"Suhbat: <b>{by_status.get('interview', 0)}</b>  ·  "
        f"Qabul: <b>{by_status.get('hired', 0)}</b>\n\n"
        "Kerakli bo'limni tanlang:"
    )
    return text, mode


@router.message(Command("chatid"))
async def cmd_chatid(message: Message) -> None:
    await message.answer(
        f"<b>Chat ID:</b> <code>{message.chat.id}</code>\n"
        f"<b>Your User ID:</b> <code>{message.from_user.id}</code>"
    )


@router.message(Command("mode"))
async def cmd_mode(message: Message, db: Database, settings: Settings) -> None:
    access = await get_hr_access(message.from_user.id, db, settings)
    if not access.is_owner:
        return

    current = await db.get_setting("application_mode", settings.default_application_mode)
    parts = (message.text or "").strip().split()
    if len(parts) > 1:
        arg = parts[1].lower()
        alias_map = {
            "modern": "modern",
            "miniapp": "modern",
            "app": "modern",
            "chat": "traditional",
            "traditional": "traditional",
            "old": "traditional",
        }
        chosen = alias_map.get(arg) or ("traditional" if current == "modern" else "modern")
    else:
        chosen = "traditional" if current == "modern" else "modern"

    await db.set_setting("application_mode", chosen)
    await message.answer(f"Rejim o'zgartirildi: <b>{t('uz', f'mode_{chosen}')}</b>")


@router.message(Command("access"))
async def cmd_access(
    message: Message,
    bot: Bot,
    db: Database,
    settings: Settings,
) -> None:
    access = await get_hr_access(message.from_user.id, db, settings)
    if not access.is_owner:
        return

    parts = (message.text or "").strip().split()
    if len(parts) == 2 and parts[1].isdigit():
        target_id = int(parts[1])
        await db.add_hr_member(
            user_id=target_id,
            branch_id="owner",
            full_name=f"Admin {target_id}",
            added_by=message.from_user.id,
        )
        await sync_user_commands(
            bot,
            target_id,
            HRAccess(is_hr=True, is_super=True, is_owner=True, branch_id=None),
        )
        await message.answer(
            f"<b>To'liq Admin ruxsati berildi</b>\n"
            f"User ID: <code>{target_id}</code>\n\n"
            "Endi bu foydalanuvchi /admin, /mode va /access buyruqlaridan foydalana oladi."
        )
        return

    if len(parts) == 3 and parts[1].lower() in ("remove", "del", "revoke") and parts[2].isdigit():
        target_id = int(parts[2])
        if settings.is_admin(target_id):
            await message.answer("Asosiy egasini (HR_ADMIN_IDS) bot orqali o'chirib bo'lmaydi.")
            return
        await db.remove_hr_member(target_id)
        await sync_user_commands(
            bot,
            target_id,
            HRAccess(is_hr=False, is_super=False, is_owner=False, branch_id=None),
        )
        await message.answer(f"Ruxsat bekor qilindi: <code>{target_id}</code>")
        return

    members = await db.list_hr_members()
    lines = [
        "<b>HR RUXSATLARI</b>",
        "────────────────────\n",
        "<b>Tezkor buyruqlar:</b>",
        "• <code>/access 123456789</code> — to'liq Admin qilish",
        "• <code>/access remove 123456789</code> — ruxsatni o'chirish\n",
        "Yoki filial HR lari uchun quyidan 1 martalik havola yarating:",
    ]
    await message.answer("\n".join(lines), reply_markup=admin_hr_access_keyboard(members))


@router.message(Command("admin"))
async def cmd_admin(message: Message, db: Database, settings: Settings) -> None:
    access = await get_hr_access(message.from_user.id, db, settings)
    if not access.is_hr:
        return

    text, mode = await _render_admin_menu(db, settings, access)
    await message.answer(
        text,
        reply_markup=admin_main_keyboard(
            mode, settings.webapp_url or None, is_super=access.is_super, is_owner=access.is_owner
        ),
    )


@router.callback_query(F.data == "admin:menu")
async def cb_admin_menu(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_hr:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return
    text, mode = await _render_admin_menu(db, settings, access)
    await callback.message.edit_text(
        text,
        reply_markup=admin_main_keyboard(
            mode, settings.webapp_url or None, is_super=access.is_super, is_owner=access.is_owner
        ),
    )
    await callback.answer()


@router.callback_query(F.data == "admin:hr_access")
async def cb_admin_hr_access(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_owner:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    members = await db.list_hr_members()
    lines = [
        "<b>HR RUXSATLARI (FILIALLAR)</b>",
        "────────────────────\n",
        "Har bir filial HR menejeriga faqat o'z filialini ko'rish uchun "
        "bir martalik maxfiy taklif havolasi yarating.\n",
    ]
    if members:
        lines.append("<b>Faol HR xodimlar:</b>")
        for m in members:
            b = get_branch(m["branch_id"])
            b_name = "Barcha filiallar" if m["branch_id"] == "all" else (b.short_uz if b else m["branch_id"])
            uname = f"@{m['username']}" if m.get("username") else f"ID:{m['user_id']}"
            lines.append(f"• {m.get('full_name') or uname} ({uname}) — <b>{b_name}</b>")
    else:
        lines.append("<i>Hozircha qo'shimcha filial HR xodimlari yo'q.</i>")

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=admin_hr_access_keyboard(members),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:invite:"))
async def cb_admin_create_invite(
    callback: CallbackQuery,
    bot: Bot,
    db: Database,
    settings: Settings,
) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_owner:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    branch_id = callback.data.split(":")[2]
    if branch_id != "all" and not get_branch(branch_id):
        await callback.answer("Filial topilmadi", show_alert=True)
        return

    token = secrets.token_urlsafe(12)
    await db.create_hr_invite(token=token, branch_id=branch_id, created_by=callback.from_user.id)

    me = await bot.get_me()
    invite_url = f"https://t.me/{me.username}?start=hr_invite_{token}"
    branch = get_branch(branch_id)
    scope_name = "Barcha filiallar (Super HR)" if branch_id == "all" else (branch.name_uz if branch else branch_id)

    await callback.message.answer(
        "<b>Bir martalik HR taklif havolasi</b>\n"
        "────────────────────\n\n"
        f"<b>Filial:</b> {scope_name}\n"
        f"<b>Havola:</b> <code>{invite_url}</code>\n\n"
        "<i>Ushbu havolani faqat kerakli HR xodimiga yuboring. "
        "Havola bir marta ishlatilgach avtomatik yopiladi.</i>"
    )
    await callback.answer("Havola yaratildi")


@router.callback_query(F.data.startswith("admin:revoke_hr:"))
async def cb_admin_revoke_hr(
    callback: CallbackQuery,
    bot: Bot,
    db: Database,
    settings: Settings,
) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_owner:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    target_user_id = int(callback.data.split(":")[2])
    await db.remove_hr_member(target_user_id)
    await sync_user_commands(bot, target_user_id, HRAccess(is_hr=False, is_super=False, branch_id=None))

    members = await db.list_hr_members()
    try:
        await callback.message.edit_reply_markup(reply_markup=admin_hr_access_keyboard(members))
    except TelegramBadRequest:
        pass
    await callback.answer("HR ruxsati bekor qilindi")


@router.callback_query(F.data == "admin:mode")
async def cb_admin_mode(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_owner:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return
    mode = await db.get_setting("application_mode", settings.default_application_mode)
    webapp_note = (
        f"\nMini App URL: <code>{settings.webapp_url}</code>"
        if settings.webapp_url
        else "\n<i>Eslatma: WEBAPP_URL .env da hali kiritilmagan (Modern rejim uchun HTTPS URL kerak).</i>"
    )
    await callback.message.edit_text(
        "<b>Ariza qabul qilish rejimi</b>\n"
        "────────────────────\n\n"
        "• <b>Modern (Mini App)</b> — zamonaviy web-anketa orqali\n"
        "• <b>An'anaviy (Chat)</b> — Telegram chatda savolma-savol\n"
        "• <b>Ikkalasi</b> — nomzod o'zi qulay usulni tanlaydi" + webapp_note,
        reply_markup=admin_mode_keyboard(mode),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:quick_mode:"))
async def cb_admin_quick_mode(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_owner:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return
    new_mode = callback.data.split(":")[2]
    if new_mode not in ("modern", "traditional"):
        await callback.answer("Invalid mode", show_alert=True)
        return
    await db.set_setting("application_mode", new_mode)
    try:
        await callback.message.edit_reply_markup(
            reply_markup=admin_main_keyboard(new_mode, settings.webapp_url or None, is_super=True, is_owner=True)
        )
    except TelegramBadRequest:
        pass
    await callback.answer(f"Rejim: {t('uz', f'mode_{new_mode}')}")


@router.callback_query(F.data.startswith("admin:set_mode:"))
async def cb_admin_set_mode(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_owner:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return
    new_mode = callback.data.split(":")[2]
    if new_mode not in ("modern", "traditional"):
        await callback.answer("Invalid mode", show_alert=True)
        return
    await db.set_setting("application_mode", new_mode)
    try:
        await callback.message.edit_reply_markup(reply_markup=admin_mode_keyboard(new_mode))
    except TelegramBadRequest:
        pass
    await callback.answer(f"Rejim yangilandi: {t('uz', f'mode_{new_mode}')}")


@router.callback_query(F.data == "admin:stats")
async def cb_admin_stats(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_hr:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    stats = await db.get_stats(branch_id=access.branch_id)
    mode = await db.get_setting("application_mode", settings.default_application_mode)
    by_status = stats["by_status"]
    by_branch = stats["by_branch"]

    lines = [
        "<b>HR STATISTIKA</b>",
        "Intellect_uz &amp; Sirius Education",
        "────────────────────\n",
        f"Jami arizalar: <b>{stats['total']}</b>",
        f"Bugun kelganlar: <b>{stats['today']}</b>\n",
        "<b>Holat bo'yicha</b>",
        f"• Yangi: <b>{by_status.get('new', 0)}</b>",
        f"• Ko'rib chiqildi: <b>{by_status.get('reviewed', 0)}</b>",
        f"• Suhbatga chaqirildi: <b>{by_status.get('interview', 0)}</b>",
        f"• Zaxira: <b>{by_status.get('reserve', 0)}</b>",
        f"• Qabul qilindi: <b>{by_status.get('hired', 0)}</b>",
        f"• Rad etildi: <b>{by_status.get('rejected', 0)}</b>",
    ]
    if access.is_super:
        lines.append("\n<b>Filiallar bo'yicha</b>")
        for branch in BRANCHES:
            cnt = by_branch.get(branch.id, 0)
            lines.append(f"• {branch.short_uz}: <b>{cnt}</b>")

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=admin_main_keyboard(
            mode, settings.webapp_url or None, is_super=access.is_super, is_owner=access.is_owner
        ),
    )
    await callback.answer()


@router.callback_query(F.data == "admin:branches")
async def cb_admin_branches(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_super:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return
    await callback.message.edit_text(
        "<b>Filialni tanlang:</b>",
        reply_markup=admin_branches_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:list:"))
async def cb_admin_list(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_hr:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    parts = callback.data.split(":")
    filter_branch = access.branch_id if access.branch_id else parts[2]
    page = int(parts[3])
    branch_arg = None if filter_branch == "all" else filter_branch

    apps = await db.list_applications(
        branch_id=branch_arg,
        limit=PAGE_SIZE + 1,
        offset=page * PAGE_SIZE,
    )
    has_next = len(apps) > PAGE_SIZE
    apps = apps[:PAGE_SIZE]

    if branch_arg:
        branch = get_branch(branch_arg)
        title = f"<b>{branch.short_uz if branch else branch_arg}</b> — arizalar (sahifa {page + 1})"
    else:
        title = f"<b>Barcha arizalar</b> (sahifa {page + 1})"

    if not apps:
        title += "\n\n<i>Hozircha arizalar mavjud emas.</i>"

    await callback.message.edit_text(
        title,
        reply_markup=admin_applications_keyboard(apps, filter_branch, page, has_next),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:view:"))
async def cb_admin_view(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_hr:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    parts = callback.data.split(":")
    app_id = int(parts[2])
    back_branch = parts[3]
    back_page = int(parts[4])

    app = await db.get_application(app_id)
    if not app or not access.can_access_branch(app["branch_id"]):
        await callback.answer("Ariza topilmadi", show_alert=True)
        return

    has_voice = bool(app.get("voice_file_id") or app.get("voice_local_path"))
    has_photo = bool(app.get("photo_file_id") or app.get("photo_local_path"))
    await callback.message.edit_text(
        format_hr_card(app, lang="uz"),
        reply_markup=admin_detail_keyboard(
            app_id=app["id"],
            current_status=app["status"],
            has_voice=has_voice,
            back_branch=back_branch,
            back_page=back_page,
            has_photo=has_photo,
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:photo:"))
async def cb_admin_photo(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_hr:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    app_id = int(callback.data.split(":")[2])
    app = await db.get_application(app_id)
    if not app or not access.can_access_branch(app["branch_id"]):
        await callback.answer("Ariza topilmadi", show_alert=True)
        return

    caption = f"Ariza #{app['id']} — {app['full_name']} ({app['phone']})"
    if app.get("photo_file_id"):
        await callback.message.answer_photo(photo=app["photo_file_id"], caption=caption)
    elif app.get("photo_local_path") and Path(app["photo_local_path"]).exists():
        await callback.message.answer_photo(photo=FSInputFile(app["photo_local_path"]), caption=caption)
    else:
        await callback.answer("Surat topilmadi", show_alert=True)
        return
    await callback.answer()


@router.callback_query(F.data.startswith("admin:voice:"))
async def cb_admin_voice(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_hr:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    app_id = int(callback.data.split(":")[2])
    app = await db.get_application(app_id)
    if not app or not access.can_access_branch(app["branch_id"]):
        await callback.answer("Ariza topilmadi", show_alert=True)
        return

    caption = f"Ariza #{app['id']} — {app['full_name']} ({app['phone']})"
    if app.get("voice_file_id"):
        await callback.message.answer_voice(voice=app["voice_file_id"], caption=caption)
    elif app.get("voice_local_path") and Path(app["voice_local_path"]).exists():
        audio_file = FSInputFile(app["voice_local_path"])
        try:
            await callback.message.answer_voice(voice=audio_file, caption=caption)
        except Exception:
            await callback.message.answer_audio(audio=audio_file, caption=caption)
    else:
        await callback.answer("Ovozli xabar topilmadi", show_alert=True)
        return
    await callback.answer()


@router.callback_query(F.data.startswith("admin:export:"))
async def cb_admin_export(callback: CallbackQuery, db: Database, settings: Settings) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_hr:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    filter_branch = access.branch_id if access.branch_id else callback.data.split(":")[2]
    branch_arg = None if filter_branch == "all" else filter_branch
    apps = await db.get_all_for_export(branch_id=branch_arg)

    if not apps:
        await callback.answer("Eksport qilish uchun arizalar yo'q", show_alert=True)
        return

    await callback.answer("Excel fayl tayyorlanmoqda...")
    content = export_applications_to_excel(apps, lang="uz")
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    suffix = filter_branch if filter_branch != "all" else "all"
    filename = f"intellect_hr_{suffix}_{stamp}.xlsx"

    await callback.message.answer_document(
        document=BufferedInputFile(content, filename=filename),
        caption=f"<b>HR Arizalar eksporti</b>\nJami: <b>{len(apps)}</b> ta ariza",
    )


@router.callback_query(F.data.startswith("hr_status:"))
async def cb_hr_group_status(
    callback: CallbackQuery,
    bot: Bot,
    db: Database,
    settings: Settings,
) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_hr:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    _, app_id_str, new_status = callback.data.split(":")
    app_id = int(app_id_str)
    old_app = await db.get_application(app_id)
    if not old_app or not access.can_access_branch(old_app["branch_id"]):
        await callback.answer("Ariza topilmadi", show_alert=True)
        return

    updated = await db.update_status(app_id, new_status, _reviewer_label(callback))
    if not updated:
        await callback.answer("Xatolik yuz berdi", show_alert=True)
        return

    try:
        await callback.message.edit_text(
            format_hr_card(updated, lang="uz"),
            reply_markup=hr_application_keyboard(updated["id"], updated["status"]),
        )
    except TelegramBadRequest:
        pass

    if old_app["status"] != new_status:
        await notify_applicant_status(bot, settings, updated, new_status)

    await callback.answer(f"Status: {t('uz', f'status_{new_status}')}")


@router.callback_query(F.data.startswith("admin_status:"))
async def cb_admin_panel_status(
    callback: CallbackQuery,
    bot: Bot,
    db: Database,
    settings: Settings,
) -> None:
    access = await get_hr_access(callback.from_user.id, db, settings)
    if not access.is_hr:
        await callback.answer(t("uz", "admin_denied"), show_alert=True)
        return

    _, app_id_str, new_status, back_branch, back_page_str = callback.data.split(":")
    app_id = int(app_id_str)
    back_page = int(back_page_str)

    old_app = await db.get_application(app_id)
    if not old_app or not access.can_access_branch(old_app["branch_id"]):
        await callback.answer("Ariza topilmadi", show_alert=True)
        return

    updated = await db.update_status(app_id, new_status, _reviewer_label(callback))
    if not updated:
        await callback.answer("Xatolik yuz berdi", show_alert=True)
        return

    has_voice = bool(updated.get("voice_file_id") or updated.get("voice_local_path"))
    has_photo = bool(updated.get("photo_file_id") or updated.get("photo_local_path"))
    try:
        await callback.message.edit_text(
            format_hr_card(updated, lang="uz"),
            reply_markup=admin_detail_keyboard(
                app_id=updated["id"],
                current_status=updated["status"],
                has_voice=has_voice,
                back_branch=back_branch,
                back_page=back_page,
                has_photo=has_photo,
            ),
        )
    except TelegramBadRequest:
        pass

    await sync_hr_group_card(bot, updated)

    if old_app["status"] != new_status:
        await notify_applicant_status(bot, settings, updated, new_status)

    await callback.answer(f"Status: {t('uz', f'status_{new_status}')}")
