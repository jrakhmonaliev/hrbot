from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from bot.config import BRANCHES, Branch, get_branch
from bot.locales import t
from bot.survey import SurveyStep


def language_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="O'zbekcha", callback_data="lang:uz")
    builder.button(text="Русский", callback_data="lang:ru")
    builder.adjust(2)
    return builder.as_markup()


def miniapp_only_keyboard(lang: str, webapp_url: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    url = f"{webapp_url.rstrip('/')}/?lang={lang}"
    builder.row(
        InlineKeyboardButton(
            text=t(lang, "btn_open_miniapp"),
            web_app=WebAppInfo(url=url),
        )
    )
    builder.row(InlineKeyboardButton(text=t(lang, "btn_change_lang"), callback_data="change_lang"))
    return builder.as_markup()


def branches_keyboard(lang: str, webapp_url: str | None = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if webapp_url:
        url = f"{webapp_url.rstrip('/')}/?lang={lang}"
        builder.row(
            InlineKeyboardButton(
                text=t(lang, "btn_open_miniapp"),
                web_app=WebAppInfo(url=url),
            )
        )
    for branch in BRANCHES:
        builder.row(
            InlineKeyboardButton(
                text=branch.get_name(lang),
                callback_data=f"branch:{branch.id}",
            )
        )
    builder.row(InlineKeyboardButton(text=t(lang, "btn_change_lang"), callback_data="change_lang"))
    return builder.as_markup()


def confirm_branch_keyboard(lang: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t(lang, "btn_start_survey"), callback_data="survey:start")
    builder.button(text=t(lang, "btn_change_branch"), callback_data="survey:change_branch")
    builder.adjust(1)
    return builder.as_markup()


def step_reply_keyboard(step: SurveyStep, lang: str, branch: Branch) -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()

    if step.input_type == "phone":
        builder.row(KeyboardButton(text=t(lang, "btn_share_phone"), request_contact=True))
    else:
        options = step.get_options(lang, branch)
        if options:
            max_opt_len = max(len(o) for o in options)
            cols = 2 if max_opt_len <= 24 else 1
            opt_buttons = [KeyboardButton(text=opt) for opt in options]
            for i in range(0, len(opt_buttons), cols):
                builder.row(*opt_buttons[i : i + cols])

            if step.input_type == "choice_or_text":
                builder.row(KeyboardButton(text=t(lang, "btn_other")))

    builder.row(
        KeyboardButton(text=t(lang, "btn_back")),
        KeyboardButton(text=t(lang, "btn_cancel")),
    )
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=False)


def review_keyboard(lang: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t(lang, "btn_confirm_submit"), callback_data="survey:submit")
    builder.button(text=t(lang, "btn_back"), callback_data="survey:review_back")
    builder.button(text=t(lang, "btn_restart"), callback_data="survey:restart")
    builder.adjust(1, 2)
    return builder.as_markup()


def hr_application_keyboard(app_id: int, current_status: str) -> InlineKeyboardMarkup:
    statuses = [
        ("reviewed", "Ko'rildi"),
        ("interview", "Suhbat"),
        ("reserve", "Zaxira"),
        ("hired", "Qabul"),
        ("rejected", "Rad etish"),
    ]
    builder = InlineKeyboardBuilder()
    for code, label in statuses:
        prefix = "✓ " if code == current_status else ""
        builder.button(text=f"{prefix}{label}", callback_data=f"hr_status:{app_id}:{code}")
    builder.adjust(2, 3)
    return builder.as_markup()


def admin_main_keyboard(
    current_mode: str = "modern",
    webapp_url: str | None = None,
    is_super: bool = True,
    is_owner: bool = False,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if webapp_url:
        hr_url = f"{webapp_url.rstrip('/')}/hr"
        builder.row(
            InlineKeyboardButton(
                text="HR Panelni ochish (Mini App)",
                web_app=WebAppInfo(url=hr_url),
            )
        )

    builder.row(
        InlineKeyboardButton(text="Statistika", callback_data="admin:stats"),
        InlineKeyboardButton(text="Oxirgi arizalar", callback_data="admin:list:all:0"),
    )
    if is_super:
        builder.row(
            InlineKeyboardButton(text="Filial bo'yicha", callback_data="admin:branches"),
            InlineKeyboardButton(text="Excel eksport (.xlsx)", callback_data="admin:export:all"),
        )
    else:
        builder.row(
            InlineKeyboardButton(text="Excel eksport (.xlsx)", callback_data="admin:export:all"),
        )

    if is_owner:
        builder.row(
            InlineKeyboardButton(text="HR ruxsatlari (Filiallar)", callback_data="admin:hr_access"),
        )
        next_mode = "traditional" if current_mode == "modern" else "modern"
        toggle_label = (
            "Rejim: Mini App  (Chat ga o'tkazish)"
            if current_mode == "modern"
            else "Rejim: Chat  (Mini App ga o'tkazish)"
        )
        builder.row(
            InlineKeyboardButton(text=toggle_label, callback_data=f"admin:quick_mode:{next_mode}")
        )
    return builder.as_markup()


def admin_hr_access_keyboard(members: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for branch in BRANCHES:
        builder.row(
            InlineKeyboardButton(
                text=f"+ Taklif havolasi: {branch.short_uz}",
                callback_data=f"admin:invite:{branch.id}",
            )
        )
    builder.row(
        InlineKeyboardButton(
            text="+ Taklif havolasi: Barcha filiallar (Super HR)",
            callback_data="admin:invite:all",
        )
    )
    for m in members:
        name = m.get("full_name") or m.get("username") or str(m["user_id"])
        branch = get_branch(m["branch_id"])
        if m["branch_id"] == "owner":
            b_label = "Admin"
        elif m["branch_id"] == "all":
            b_label = "Barcha"
        else:
            b_label = branch.short_uz if branch else m["branch_id"]
        builder.row(
            InlineKeyboardButton(
                text=f"O'chirish: {name[:18]} ({b_label[:16]})",
                callback_data=f"admin:revoke_hr:{m['user_id']}",
            )
        )
    builder.row(InlineKeyboardButton(text="← Asosiy menyu", callback_data="admin:menu"))
    return builder.as_markup()


def admin_mode_keyboard(current_mode: str) -> InlineKeyboardMarkup:
    modes = [
        ("modern", "Modern (Mini App)"),
        ("traditional", "An'anaviy (Chat)"),
    ]
    builder = InlineKeyboardBuilder()
    for code, label in modes:
        prefix = "✓ " if code == current_mode else ""
        builder.button(text=f"{prefix}{label}", callback_data=f"admin:set_mode:{code}")
    builder.button(text="← Asosiy menyu", callback_data="admin:menu")
    builder.adjust(1)
    return builder.as_markup()


def admin_branches_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for branch in BRANCHES:
        builder.button(
            text=branch.short_uz,
            callback_data=f"admin:list:{branch.id}:0",
        )
    builder.button(text="← Asosiy menyu", callback_data="admin:menu")
    builder.adjust(1)
    return builder.as_markup()


def admin_applications_keyboard(
    apps: list[dict],
    filter_branch: str,
    page: int,
    has_next: bool,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    status_tags = {
        "new": "YANGI",
        "reviewed": "KO'RILDI",
        "interview": "SUHBAT",
        "reserve": "ZAXIRA",
        "hired": "QABUL",
        "rejected": "RAD",
    }
    for app in apps:
        tag = status_tags.get(app["status"], app["status"].upper())
        name = app["full_name"][:22]
        builder.button(
            text=f"#{app['id']} · {name} [{tag}]",
            callback_data=f"admin:view:{app['id']}:{filter_branch}:{page}",
        )
    builder.adjust(1)

    nav_buttons: list[InlineKeyboardButton] = []
    if page > 0:
        nav_buttons.append(
            InlineKeyboardButton(text="← Oldingi", callback_data=f"admin:list:{filter_branch}:{page - 1}")
        )
    if has_next:
        nav_buttons.append(
            InlineKeyboardButton(text="Keyingi →", callback_data=f"admin:list:{filter_branch}:{page + 1}")
        )
    if nav_buttons:
        builder.row(*nav_buttons)

    if filter_branch != "all":
        builder.row(
            InlineKeyboardButton(
                text="Shu filialni Excel ga yuklash",
                callback_data=f"admin:export:{filter_branch}",
            )
        )
    builder.row(InlineKeyboardButton(text="← Asosiy menyu", callback_data="admin:menu"))
    return builder.as_markup()


def admin_detail_keyboard(
    app_id: int,
    current_status: str,
    has_voice: bool,
    back_branch: str,
    back_page: int,
    has_photo: bool = False,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    statuses = [
        ("reviewed", "Ko'rildi"),
        ("interview", "Suhbat"),
        ("reserve", "Zaxira"),
        ("hired", "Qabul"),
        ("rejected", "Rad etish"),
    ]
    for code, label in statuses:
        prefix = "✓ " if code == current_status else ""
        builder.button(
            text=f"{prefix}{label}",
            callback_data=f"admin_status:{app_id}:{code}:{back_branch}:{back_page}",
        )
    builder.adjust(2, 3)
    media_buttons: list[InlineKeyboardButton] = []
    if has_photo:
        media_buttons.append(
            InlineKeyboardButton(text="Suratni ko'rish", callback_data=f"admin:photo:{app_id}")
        )
    if has_voice:
        media_buttons.append(
            InlineKeyboardButton(text="Ovozli xabarni tinglash", callback_data=f"admin:voice:{app_id}")
        )
    if media_buttons:
        builder.row(*media_buttons)
    builder.row(
        InlineKeyboardButton(text="← Ro'yxatga qaytish", callback_data=f"admin:list:{back_branch}:{back_page}")
    )
    return builder.as_markup()
