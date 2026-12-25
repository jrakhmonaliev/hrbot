from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


BranchType = Literal["school", "center"]
ApplicationMode = Literal["modern", "traditional"]


@dataclass(frozen=True)
class Branch:
    id: str
    type: BranchType
    icon: str
    name_uz: str
    name_ru: str
    short_uz: str
    short_ru: str
    location_uz: str
    location_ru: str
    env_group_field: str

    def get_name(self, lang: str) -> str:
        return self.name_ru if lang == "ru" else self.name_uz

    def get_short(self, lang: str) -> str:
        return self.short_ru if lang == "ru" else self.short_uz

    def get_location(self, lang: str) -> str:
        return self.location_ru if lang == "ru" else self.location_uz


BRANCHES: tuple[Branch, ...] = (
    Branch(
        id="sirius_edu_city",
        type="school",
        icon="•",
        name_uz="Sirius Edu City (maktab)",
        name_ru="Sirius Edu City (школа)",
        short_uz="Sirius Edu City",
        short_ru="Sirius Edu City",
        location_uz="Xususiy maktab · Farg'ona",
        location_ru="Частная школа · Фергана",
        env_group_field="hr_group_sirius_edu_city",
    ),
    Branch(
        id="sirius_intellect_school",
        type="school",
        icon="•",
        name_uz="Sirius Intellect School (maktab)",
        name_ru="Sirius Intellect School (школа)",
        short_uz="Sirius Intellect School",
        short_ru="Sirius Intellect School",
        location_uz="Xususiy maktab · Farg'ona",
        location_ru="Частная школа · Фергана",
        env_group_field="hr_group_sirius_intellect_school",
    ),
    Branch(
        id="intellect_fergana_city",
        type="center",
        icon="•",
        name_uz="Intellect_uz (o'quv markaz, Farg'ona shahar)",
        name_ru="Intellect_uz (учебный центр, г. Фергана)",
        short_uz="Intellect_uz (Farg'ona shahar)",
        short_ru="Intellect_uz (г. Фергана)",
        location_uz="O'quv markaz · Farg'ona shahar",
        location_ru="Учебный центр · г. Фергана",
        env_group_field="hr_group_intellect_fergana_city",
    ),
    Branch(
        id="intellect_fergana_tarona",
        type="center",
        icon="•",
        name_uz="Intellect_uz (o'quv markaz, Farg'ona Tarona ko'chasi filiali)",
        name_ru="Intellect_uz (учебный центр, Фергана, ул. Тарона)",
        short_uz="Intellect_uz (Tarona filiali)",
        short_ru="Intellect_uz (филиал Тарона)",
        location_uz="O'quv markaz · Tarona ko'chasi",
        location_ru="Учебный центр · ул. Тарона",
        env_group_field="hr_group_intellect_fergana_tarona",
    ),
    Branch(
        id="intellect_kokand",
        type="center",
        icon="•",
        name_uz="Intellect_uz (o'quv markaz, Qo'qon filiali)",
        name_ru="Intellect_uz (учебный центр, Кокандский филиал)",
        short_uz="Intellect_uz (Qo'qon filiali)",
        short_ru="Intellect_uz (Кокандский филиал)",
        location_uz="O'quv markaz · Qo'qon",
        location_ru="Учебный центр · Коканд",
        env_group_field="hr_group_intellect_kokand",
    ),
)

BRANCHES_BY_ID: dict[str, Branch] = {b.id: b for b in BRANCHES}


def get_branch(branch_id: str) -> Branch | None:
    return BRANCHES_BY_ID.get(branch_id)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str = Field(default="", alias="BOT_TOKEN")
    hr_admin_ids: Annotated[list[int], NoDecode] = Field(default_factory=list, alias="HR_ADMIN_IDS")
    hr_group_id: int | None = Field(default=None, alias="HR_GROUP_ID")

    # Optional branch-specific HR Telegram group/channel IDs.
    hr_group_sirius_edu_city: int | None = Field(default=None, alias="HR_GROUP_SIRIUS_EDU_CITY")
    hr_group_sirius_intellect_school: int | None = Field(default=None, alias="HR_GROUP_SIRIUS_INTELLECT_SCHOOL")
    hr_group_intellect_fergana_city: int | None = Field(default=None, alias="HR_GROUP_INTELLECT_FERGANA_CITY")
    hr_group_intellect_fergana_tarona: int | None = Field(default=None, alias="HR_GROUP_INTELLECT_FERGANA_TARONA")
    hr_group_intellect_kokand: int | None = Field(default=None, alias="HR_GROUP_INTELLECT_KOKAND")

    # Web Server & Telegram Mini App
    webapp_url: str = Field(default="", alias="WEBAPP_URL")
    web_host: str = Field(default="0.0.0.0", alias="WEB_HOST")
    web_port: int = Field(default=8000, validation_alias=AliasChoices("PORT", "WEB_PORT"))
    hr_dashboard_password: str = Field(default="intellect2026", alias="HR_DASHBOARD_PASSWORD")
    default_application_mode: ApplicationMode = Field(default="modern", alias="DEFAULT_APPLICATION_MODE")

    db_path: Path = Field(default=Path("data/hr_bot.db"), alias="DB_PATH")
    uploads_dir: Path = Field(default=Path("data/voices"), alias="UPLOADS_DIR")
    notify_applicant_on_status_change: bool = Field(
        default=True,
        alias="NOTIFY_APPLICANT_ON_STATUS_CHANGE",
    )

    @field_validator("default_application_mode", mode="before")
    @classmethod
    def normalize_mode(cls, v: object) -> str:
        val = str(v or "modern").strip().lower()
        return "traditional" if val == "traditional" else "modern"

    @field_validator("hr_admin_ids", mode="before")
    @classmethod
    def parse_admin_ids(cls, v: object) -> list[int]:
        if v is None or v == "":
            return []
        if isinstance(v, int):
            return [v]
        if isinstance(v, list):
            return [int(x) for x in v]
        if isinstance(v, str):
            return [int(part.strip()) for part in v.split(",") if part.strip()]
        raise ValueError("HR_ADMIN_IDS must be a comma-separated list of integer Telegram user IDs")

    @field_validator(
        "hr_group_id",
        "hr_group_sirius_edu_city",
        "hr_group_sirius_intellect_school",
        "hr_group_intellect_fergana_city",
        "hr_group_intellect_fergana_tarona",
        "hr_group_intellect_kokand",
        mode="before",
    )
    @classmethod
    def parse_optional_int(cls, v: object) -> int | None:
        if v is None or str(v).strip() == "":
            return None
        return int(str(v).strip())

    @model_validator(mode="after")
    def fallback_railway_domain(self) -> Settings:
        if not self.webapp_url.strip():
            railway_domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip()
            if railway_domain:
                self.webapp_url = f"https://{railway_domain}"
        return self

    def get_target_group_id(self, branch_id: str) -> int | None:
        branch = get_branch(branch_id)
        if branch:
            branch_group = getattr(self, branch.env_group_field, None)
            if branch_group is not None:
                return branch_group
        return self.hr_group_id

    def is_admin(self, user_id: int) -> bool:
        return user_id in self.hr_admin_ids
