from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from bot.config import get_branch
from bot.locales import t
from bot.survey import SURVEY_STEPS, calculate_age


def export_applications_to_excel(applications: list[dict[str, Any]], lang: str = "uz") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "HR Arizalar" if lang == "uz" else "HR Заявки"

    base_headers = [
        "ID",
        "Sana (UTC)" if lang == "uz" else "Дата (UTC)",
        "Status",
        "Filial" if lang == "uz" else "Филиал",
        "Til" if lang == "uz" else "Язык",
        "Telegram",
        "Yosh" if lang == "uz" else "Возраст",
    ]
    step_headers = [step.get_label(lang) for step in SURVEY_STEPS]
    extra_headers = [
        "Manba" if lang == "uz" else "Источник",
        "HR izohi" if lang == "uz" else "Заметка HR",
        "Mas'ul HR" if lang == "uz" else "Ответственный HR",
    ]
    headers = base_headers + step_headers + extra_headers

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

    ws.append(headers)
    ws.row_dimensions[1].height = 28
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_align

    alt_fill = PatternFill(start_color="F2F6FA", end_color="F2F6FA", fill_type="solid")
    cell_align = Alignment(vertical="top", wrap_text=True)

    for row_idx, app in enumerate(applications, start=2):
        answers: dict[str, Any] = app["answers"]
        branch = get_branch(app["branch_id"])
        branch_name = branch.get_name(lang) if branch else app["branch_id"]
        status_label = t(lang, f"status_{app['status']}")
        username = f"@{app['username']}" if app.get("username") else str(app["user_id"])
        age = calculate_age(answers.get("birth_date"))

        row_values: list[Any] = [
            app["id"],
            app["created_at"].replace("T", " "),
            status_label,
            branch_name,
            app.get("language", "uz").upper(),
            username,
            age if age is not None else "",
        ]
        for step in SURVEY_STEPS:
            if step.key == "family_voice":
                dur = app.get("voice_duration", 0)
                has_voice = bool(app.get("voice_file_id") or app.get("voice_local_path"))
                row_values.append(f"Voice ({dur}s)" if has_voice else "")
            elif step.key == "photo":
                has_photo = bool(app.get("photo_file_id") or app.get("photo_local_path"))
                row_values.append(("Yuklangan" if lang == "uz" else "Да") if has_photo else "")
            else:
                row_values.append(str(answers.get(step.key, "")))

        row_values.append(app.get("source", "chat"))
        row_values.append(app.get("hr_notes") or "")
        row_values.append(app.get("reviewed_by") or "")
        ws.append(row_values)

        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.alignment = cell_align
            if row_idx % 2 == 0:
                cell.fill = alt_fill

    for col_idx, header in enumerate(headers, start=1):
        max_len = len(str(header))
        for row_idx in range(2, len(applications) + 2):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, min(len(str(val)), 42))
        ws.column_dimensions[get_column_letter(col_idx)].width = max(max_len + 4, 12)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
