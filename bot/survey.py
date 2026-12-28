from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal

from bot.config import Branch, get_branch
from bot.locales import get_list, t

InputType = Literal["text", "choice", "choice_or_text", "phone", "date", "voice", "photo"]


@dataclass(frozen=True)
class SurveyStep:
    key: str
    text_key: str
    input_type: InputType
    label_uz: str
    label_ru: str
    options_key: str | None = None
    min_len: int = 2

    def get_label(self, lang: str) -> str:
        return self.label_ru if lang == "ru" else self.label_uz

    def get_options(self, lang: str, branch: Branch) -> list[str]:
        if not self.options_key:
            return []
        return get_list(lang, self.options_key)


SURVEY_STEPS: tuple[SurveyStep, ...] = (
    SurveyStep("position", "q_position", "text", "Lavozim", "Должность", min_len=2),
    SurveyStep("why_branch", "q_why_branch", "text", "Nima uchun shu filial", "Почему этот филиал", min_len=5),
    SurveyStep("full_name", "q_full_name", "text", "Ism-familiya", "ФИО", min_len=3),
    SurveyStep("phone", "q_phone", "phone", "Telefon", "Телефон"),
    SurveyStep("address", "q_address", "text", "Manzil (propiska)", "Адрес (прописка)", min_len=3),
    SurveyStep("birth_date", "q_birth_date", "date", "Tug'ilgan sana", "Дата рождения"),
    SurveyStep("photo", "q_photo", "photo", "Rasmiy surat", "Фотография"),
    SurveyStep("experience", "q_experience", "choice_or_text", "Ish tajribasi", "Опыт работы", options_key="opts_no_experience"),
    SurveyStep("marital_status", "q_marital_status", "choice", "Oilaviy holati", "Семейное положение", options_key="opts_marital"),
    SurveyStep("family_voice", "q_family_voice", "voice", "Oila haqida ovozli xabar", "Голосовое о семье"),
    SurveyStep("russian_level", "q_russian_level", "choice", "Rus tili", "Русский язык", options_key="opts_russian"),
    SurveyStep("english_level", "q_english_level", "choice", "Ingliz tili", "Английский язык", options_key="opts_english"),
    SurveyStep("reference_consent", "q_reference_consent", "choice", "Surishtirishga rozilik", "Согласие на рекомендации", options_key="opts_reference_consent"),
    SurveyStep("reference_contact", "q_reference_contact", "choice_or_text", "Tavsiya beruvchi", "Рекомендатель", options_key="opts_no_reference"),
    SurveyStep("work_duration", "q_work_duration", "choice_or_text", "Ishlash muddati", "Срок работы", options_key="opts_work_duration"),
    SurveyStep("overtime", "q_overtime", "choice", "Ishdan keyin qolish", "Переработки", options_key="opts_overtime"),
    SurveyStep("health", "q_health", "choice_or_text", "Sog'liq holati", "Состояние здоровья", options_key="opts_health"),
    SurveyStep("why_late", "q_why_late", "text", "Kech qolish sababi", "Причина опозданий", min_len=3),
    SurveyStep("why_steal", "q_why_steal", "text", "O'g'rilik sababi", "Причина краж", min_len=3),
    SurveyStep("good_vs_bad_workers", "q_good_vs_bad_workers", "text", "Yaxshi vs yomon ishchilar", "Хорошие и плохие сотрудники", min_len=3),
    SurveyStep("prev_salary", "q_prev_salary", "choice_or_text", "Oldingi maosh", "Предыдущая зарплата", options_key="opts_no_prev_salary"),
    SurveyStep("expected_salary", "q_expected_salary", "text", "Kutilayotgan maosh", "Ожидаемая зарплата", min_len=2),
    SurveyStep("courses", "q_courses", "choice_or_text", "O'qigan kurslar", "Пройденные курсы", options_key="opts_no_courses"),
)

TOTAL_STEPS = len(SURVEY_STEPS)


def format_progress_bar(current: int, total: int, width: int = 10) -> str:
    filled = round((current / total) * width)
    return "█" * filled + "░" * (width - filled)


def format_step_prompt(step_index: int, lang: str, branch: Branch) -> str:
    step = SURVEY_STEPS[step_index]
    bar = format_progress_bar(step_index + 1, TOTAL_STEPS)
    header = t(lang, "progress_header", current=step_index + 1, total=TOTAL_STEPS, bar=bar)
    body = t(lang, step.text_key, branch=branch.get_name(lang))
    return header + body


def validate_phone(raw: str) -> str | None:
    cleaned = re.sub(r"[\s\-\(\)]", "", raw.strip())
    if cleaned.startswith("998") and len(cleaned) == 12 and cleaned.isdigit():
        cleaned = "+" + cleaned
    elif len(cleaned) == 9 and cleaned.isdigit():
        cleaned = "+998" + cleaned
    if re.fullmatch(r"\+?\d{9,15}", cleaned):
        return cleaned if cleaned.startswith("+") else f"+{cleaned}"
    return None


def validate_birth_date(raw: str) -> str | None:
    text = raw.strip().replace("/", ".").replace("-", ".")
    try:
        parsed = datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError:
        return None
    today = date.today()
    age = today.year - parsed.year - ((today.month, today.day) < (parsed.month, parsed.day))
    if age < 14 or age > 85:
        return None
    return parsed.strftime("%d.%m.%Y")


def calculate_age(dob_str: str | None) -> int | None:
    if not dob_str:
        return None
    try:
        parsed = datetime.strptime(dob_str.strip(), "%d.%m.%Y").date()
    except ValueError:
        return None
    today = date.today()
    return today.year - parsed.year - ((today.month, today.day) < (parsed.month, parsed.day))


def format_review_message(answers: dict[str, Any], branch: Branch, lang: str) -> str:
    lines = [t(lang, "review_title")]
    lines.append(f"<b>Filial:</b> {html.escape(branch.get_name(lang))}\n")
    for idx, step in enumerate(SURVEY_STEPS, start=1):
        label = step.get_label(lang)
        if step.key == "family_voice":
            duration = answers.get("voice_duration", 0)
            val_display = f"Ovozli xabar ({duration}s)" if answers.get("voice_file_id") else "—"
        elif step.key == "photo":
            val_display = "Yuklangan" if answers.get("photo_file_id") else "—"
        else:
            raw_val = str(answers.get(step.key, "—"))
            val_display = html.escape(raw_val)
            if len(val_display) > 120:
                val_display = val_display[:117] + "..."
        lines.append(f"<b>{idx}. {label}:</b> {val_display}")
    lines.append(t(lang, "review_footer"))
    return "\n".join(lines)


def format_hr_card(app: dict[str, Any], lang: str = "uz") -> str:
    branch = get_branch(app["branch_id"])
    branch_name = branch.get_name(lang) if branch else app["branch_id"]
    answers: dict[str, Any] = app["answers"]

    status_key = f"status_{app['status']}"
    status_label = t(lang, status_key)
    age = calculate_age(answers.get("birth_date"))
    age_suffix = f" ({age} yosh)" if (age is not None and lang == "uz") else (f" ({age} лет)" if age is not None else "")

    username = f"@{app['username']}" if app.get("username") else "—"
    lang_badge = "UZ" if app.get("language") == "uz" else "RU"

    esc = lambda key: html.escape(str(answers.get(key, "—")))

    lines = [
        f"<b>ARIZA #{app['id']}</b>  ·  [{status_label.upper()}]",
        f"<b>Filial:</b> {html.escape(branch_name)}",
        f"<b>Lavozim:</b> {esc('position')}",
        "────────────────────",
        f"<b>F.I.Sh:</b> {esc('full_name')}",
        f"<b>Telefon:</b> {esc('phone')}",
        f"<b>Tug'ilgan sana:</b> {esc('birth_date')}{age_suffix}",
        f"<b>Manzil:</b> {esc('address')}",
        f"<b>Oilaviy holati:</b> {esc('marital_status')}",
        f"<b>Rus tili:</b> {esc('russian_level')}  ·  <b>Ingliz tili:</b> {esc('english_level')}",
        f"<b>Telegram:</b> {html.escape(username)} (ID: <code>{app['user_id']}</code>) · {lang_badge}",
        "────────────────────",
        f"<b>Nima uchun shu filial:</b> {esc('why_branch')}",
        f"<b>Tajriba:</b> {esc('experience')}",
        f"<b>Surishtirishga rozilik:</b> {esc('reference_consent')}",
        f"<b>Tavsiya beruvchi:</b> {esc('reference_contact')}",
        f"<b>Ishlash muddati:</b> {esc('work_duration')}  ·  <b>Overtime:</b> {esc('overtime')}",
        f"<b>Sog'liq:</b> {esc('health')}",
        f"<b>Oldingi maosh:</b> {esc('prev_salary')} → <b>Kutilayotgan:</b> {esc('expected_salary')}",
        f"<b>Kurslar:</b> {esc('courses')}",
        "────────────────────",
        f"<b>Kech qolish sababi:</b> {esc('why_late')}",
        f"<b>O'g'rilik sababi:</b> {esc('why_steal')}",
        f"<b>Yaxshi vs yomon ishchilar:</b> {esc('good_vs_bad_workers')}",
    ]

    if app.get("photo_file_id") or app.get("photo_local_path"):
        lines.append("\n<i>Rasmiy surat quyida biriktirilgan.</i>")

    if app.get("voice_file_id") or app.get("voice_local_path"):
        lines.append(f"\n<i>Oila haqidagi ovozli xabar ({app.get('voice_duration', 0)} soniya) quyida biriktirilgan.</i>")

    if app.get("hr_notes"):
        lines.append(f"\n<b>HR izohi:</b> {html.escape(str(app['hr_notes']))}")

    if app.get("reviewed_by"):
        lines.append(f"<i>Mas'ul HR: {html.escape(str(app['reviewed_by']))}</i>")

    text = "\n".join(lines)
    if len(text) > 4050:
        text = text[:4040] + "\n..."
    return text
