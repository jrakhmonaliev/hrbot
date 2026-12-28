from __future__ import annotations

import logging
from typing import Any

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from bot.config import Settings, get_branch
from bot.database import Database
from bot.keyboards import (
    branches_keyboard,
    review_keyboard,
    step_reply_keyboard,
)
from bot.locales import t
from bot.notifications import dispatch_application_to_hr
from bot.states import SurveyStates
from bot.survey import (
    SURVEY_STEPS,
    TOTAL_STEPS,
    format_review_message,
    format_step_prompt,
    validate_birth_date,
    validate_phone,
)

logger = logging.getLogger(__name__)
router = Router(name="survey")


async def _send_step(message: Message, state: FSMContext, step_index: int) -> None:
    data = await state.get_data()
    lang = data.get("lang", "uz")
    branch = get_branch(data["branch_id"])
    if not branch:
        return

    if step_index >= TOTAL_STEPS:
        await state.set_state(SurveyStates.reviewing)
        review_text = format_review_message(data.get("answers", {}), branch, lang)
        await message.answer("—", reply_markup=ReplyKeyboardRemove())
        await message.answer(review_text, reply_markup=review_keyboard(lang))
        return

    step = SURVEY_STEPS[step_index]
    await state.update_data(step_index=step_index, awaiting_custom=False)
    await state.set_state(SurveyStates.answering)
    await message.answer(
        format_step_prompt(step_index, lang, branch),
        reply_markup=step_reply_keyboard(step, lang, branch),
    )


@router.callback_query(F.data == "survey:start")
async def cb_start_survey(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if not data.get("branch_id"):
        await callback.answer("Please select a branch first / Avval filialni tanlang", show_alert=True)
        return
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer()
    await _send_step(callback.message, state, 0)


@router.callback_query(F.data == "survey:review_back")
async def cb_review_back(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer()
    await _send_step(callback.message, state, TOTAL_STEPS - 1)


@router.callback_query(F.data == "survey:restart")
async def cb_restart_survey(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    lang = data.get("lang", "uz")
    await state.update_data(answers={}, step_index=0)
    await state.set_state(SurveyStates.choosing_branch)
    await callback.message.edit_text(
        t(lang, "welcome_and_intro"),
        reply_markup=branches_keyboard(lang),
    )
    await callback.answer()


@router.callback_query(F.data == "survey:submit")
async def cb_submit_survey(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    db: Database,
    settings: Settings,
) -> None:
    data = await state.get_data()
    lang = data.get("lang", "uz")
    branch_id = data.get("branch_id")
    answers: dict[str, Any] = data.get("answers", {})
    branch = get_branch(branch_id) if branch_id else None

    if not branch or not answers:
        await callback.answer("Session expired. Please /start again.", show_alert=True)
        return

    voice_file_id = answers.get("voice_file_id")
    voice_duration = int(answers.get("voice_duration", 0))
    photo_file_id = answers.get("photo_file_id")

    app_id = await db.create_application(
        user_id=callback.from_user.id,
        username=callback.from_user.username,
        language=lang,
        branch_id=branch.id,
        answers=answers,
        voice_file_id=voice_file_id,
        voice_duration=voice_duration,
        photo_file_id=photo_file_id,
    )

    await state.clear()
    await callback.message.edit_text(
        t(
            lang,
            "submitted_success",
            app_id=app_id,
            branch=branch.get_name(lang),
            position=answers.get("position", ""),
        )
    )
    await callback.answer()

    app = await db.get_application(app_id)
    if app:
        await dispatch_application_to_hr(bot, db, settings, app)


@router.message(SurveyStates.answering)
async def handle_survey_answer(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    lang: str = data.get("lang", "uz")
    step_index: int = data.get("step_index", 0)
    branch = get_branch(data.get("branch_id", ""))
    if not branch or step_index >= TOTAL_STEPS:
        return

    step = SURVEY_STEPS[step_index]
    text = (message.text or "").strip()

    if text == t(lang, "btn_cancel"):
        await state.clear()
        await message.answer(t(lang, "cancelled"), reply_markup=ReplyKeyboardRemove())
        return

    if text == t(lang, "btn_back"):
        if step_index == 0:
            await state.set_state(SurveyStates.choosing_branch)
            await message.answer("—", reply_markup=ReplyKeyboardRemove())
            await message.answer(
                t(lang, "welcome_and_intro"),
                reply_markup=branches_keyboard(lang),
            )
            return
        await _send_step(message, state, step_index - 1)
        return

    if text == t(lang, "btn_other") and step.input_type == "choice_or_text":
        await state.update_data(awaiting_custom=True)
        await message.answer(t(lang, "write_custom_answer"))
        return

    answers: dict[str, Any] = dict(data.get("answers", {}))

    if step.input_type == "phone":
        raw_phone = message.contact.phone_number if message.contact else text
        validated = validate_phone(raw_phone)
        if not validated:
            await message.answer(t(lang, "err_phone"))
            return
        answers[step.key] = validated

    elif step.input_type == "date":
        if not text:
            await message.answer(t(lang, "err_birth_date"))
            return
        validated_date = validate_birth_date(text)
        if not validated_date:
            await message.answer(t(lang, "err_birth_date"))
            return
        answers[step.key] = validated_date

    elif step.input_type == "voice":
        if not message.voice:
            await message.answer(t(lang, "err_voice_required"))
            return
        duration = message.voice.duration or 0
        if duration > 70:
            await message.answer(t(lang, "err_voice_too_long", duration=duration))
            return
        if duration < 3:
            await message.answer(t(lang, "err_voice_too_short"))
            return
        answers["voice_file_id"] = message.voice.file_id
        answers["voice_duration"] = duration
        answers[step.key] = f"Voice ({duration}s)"

    elif step.input_type == "photo":
        file_id: str | None = None
        if message.photo:
            file_id = message.photo[-1].file_id
        elif message.document and (message.document.mime_type or "").startswith("image/"):
            file_id = message.document.file_id
        if not file_id:
            await message.answer(t(lang, "err_photo_required"))
            return
        answers["photo_file_id"] = file_id
        answers[step.key] = "Photo"

    else:
        if not text:
            await message.answer(t(lang, "err_text_required"))
            return
        if len(text) < step.min_len:
            await message.answer(t(lang, "err_too_short"))
            return
        answers[step.key] = text

    await state.update_data(answers=answers)
    await _send_step(message, state, step_index + 1)
