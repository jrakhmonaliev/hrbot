from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.access import HRAccess, sync_user_commands
from bot.config import Settings, get_branch
from bot.database import Database
from bot.keyboards import (
    admin_main_keyboard,
    branches_keyboard,
    confirm_branch_keyboard,
    language_keyboard,
    miniapp_only_keyboard,
)
from bot.locales import t
from bot.states import SurveyStates

router = Router(name="start")


async def _show_entry_for_mode(
    callback: CallbackQuery,
    state: FSMContext,
    lang: str,
    db: Database,
    settings: Settings,
) -> None:
    mode = await db.get_setting("application_mode", settings.default_application_mode)
    has_webapp = bool(settings.webapp_url.strip())

    await state.set_state(SurveyStates.choosing_branch)
    if mode == "modern" and has_webapp:
        await callback.message.edit_text(
            t(lang, "welcome_modern_only"),
            reply_markup=miniapp_only_keyboard(lang, settings.webapp_url),
        )
    else:
        await callback.message.edit_text(
            t(lang, "welcome_and_intro"),
            reply_markup=branches_keyboard(lang, webapp_url=None),
        )


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    bot: Bot,
    db: Database,
    settings: Settings,
) -> None:
    await state.clear()

    # Private one-time Branch HR invite link: /start hr_invite_<token>
    arg = (command.args or "").strip()
    if arg.startswith("hr_invite_"):
        invite_token = arg.removeprefix("hr_invite_")
        invite = await db.consume_hr_invite(
            token=invite_token,
            user_id=message.from_user.id,
            full_name=message.from_user.full_name or "",
            username=message.from_user.username,
        )
        if invite:
            is_super = invite["branch_id"] == "all"
            access = HRAccess(
                is_hr=True,
                is_super=is_super,
                is_owner=False,
                branch_id=None if is_super else invite["branch_id"],
            )
            await sync_user_commands(bot, message.from_user.id, access)
            branch = get_branch(invite["branch_id"])
            scope_label = "Barcha filiallar (HR)" if is_super else (branch.name_uz if branch else invite["branch_id"])
            mode = await db.get_setting("application_mode", settings.default_application_mode)
            await message.answer(
                "<b>HR ruxsati faollashtirildi</b>\n"
                "────────────────────\n\n"
                f"<b>Biriktirilgan filial:</b> {scope_label}\n\n"
                "Endi siz /admin buyrug'i orqali arizalarni ko'rishingiz va boshqarishingiz mumkin.",
                reply_markup=admin_main_keyboard(
                    current_mode=mode,
                    webapp_url=settings.webapp_url or None,
                    is_super=is_super,
                    is_owner=False,
                ),
            )
            return

    await state.set_state(SurveyStates.choosing_language)
    await message.answer(
        t("uz", "choose_language"),
        reply_markup=language_keyboard(),
    )


@router.message(Command("lang"))
async def cmd_lang(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(SurveyStates.choosing_language)
    await message.answer(
        t("uz", "choose_language"),
        reply_markup=language_keyboard(),
    )


@router.callback_query(F.data == "change_lang")
async def cb_change_lang(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(SurveyStates.choosing_language)
    await callback.message.edit_text(
        t("uz", "choose_language"),
        reply_markup=language_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("lang:"))
async def cb_select_language(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    settings: Settings,
) -> None:
    lang = callback.data.split(":", 1)[1]
    if lang not in ("uz", "ru"):
        lang = "uz"
    await state.update_data(lang=lang)
    await _show_entry_for_mode(callback, state, lang, db, settings)
    await callback.answer()


@router.callback_query(F.data.startswith("branch:"))
async def cb_select_branch(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    lang = data.get("lang", "uz")
    branch_id = callback.data.split(":", 1)[1]
    branch = get_branch(branch_id)
    if not branch:
        await callback.answer("Branch not found", show_alert=True)
        return

    await state.update_data(branch_id=branch.id, answers={}, step_index=0)
    await state.set_state(SurveyStates.confirm_branch)
    await callback.message.edit_text(
        t(lang, "branch_selected", branch=branch.get_name(lang)),
        reply_markup=confirm_branch_keyboard(lang),
    )
    await callback.answer()


@router.callback_query(F.data == "survey:change_branch")
async def cb_change_branch(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    settings: Settings,
) -> None:
    data = await state.get_data()
    lang = data.get("lang", "uz")
    await _show_entry_for_mode(callback, state, lang, db, settings)
    await callback.answer()
