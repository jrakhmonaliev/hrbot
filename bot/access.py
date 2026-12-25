from __future__ import annotations

import logging
from dataclasses import dataclass

from aiogram import Bot
from aiogram.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault

from bot.config import Settings
from bot.database import Database

logger = logging.getLogger(__name__)

PUBLIC_COMMANDS = [
    BotCommand(command="start", description="Ariza topshirish / Подать заявку"),
    BotCommand(command="lang", description="Tilni o'zgartirish / Сменить язык"),
]

BRANCH_HR_COMMANDS = [
    *PUBLIC_COMMANDS,
    BotCommand(command="admin", description="HR Panel"),
]

SUPER_ADMIN_COMMANDS = [
    *PUBLIC_COMMANDS,
    BotCommand(command="admin", description="HR Admin Panel"),
    BotCommand(command="mode", description="Rejimni o'zgartirish (Mini App / Chat)"),
    BotCommand(command="access", description="Admin / HR ruxsatlarini boshqarish"),
]


@dataclass(frozen=True)
class HRAccess:
    is_hr: bool
    is_super: bool  # Can view all 5 branches
    is_owner: bool = False  # Only env HR_ADMIN_IDS: can manage HR invites & switch bot mode
    branch_id: str | None = None  # None means all branches

    def can_access_branch(self, branch_id: str) -> bool:
        if not self.is_hr:
            return False
        if self.is_super or self.branch_id is None:
            return True
        return self.branch_id == branch_id


async def get_hr_access(user_id: int, db: Database, settings: Settings) -> HRAccess:
    if settings.is_admin(user_id):
        return HRAccess(is_hr=True, is_super=True, is_owner=True, branch_id=None)

    member = await db.get_hr_member(user_id)
    if member:
        if member["branch_id"] == "owner":
            return HRAccess(is_hr=True, is_super=True, is_owner=True, branch_id=None)
        if member["branch_id"] == "all":
            return HRAccess(is_hr=True, is_super=True, is_owner=False, branch_id=None)
        return HRAccess(is_hr=True, is_super=False, is_owner=False, branch_id=member["branch_id"])

    return HRAccess(is_hr=False, is_super=False, is_owner=False, branch_id=None)


async def sync_user_commands(bot: Bot, user_id: int, access: HRAccess) -> None:
    """Apply private per-chat Telegram commands so only HR accounts see /admin."""
    try:
        scope = BotCommandScopeChat(chat_id=user_id)
        if access.is_owner:
            await bot.set_my_commands(SUPER_ADMIN_COMMANDS, scope=scope)
        elif access.is_hr:
            await bot.set_my_commands(BRANCH_HR_COMMANDS, scope=scope)
        else:
            await bot.delete_my_commands(scope=scope)
    except Exception as exc:
        logger.debug("Could not sync scoped commands for user %s: %s", user_id, exc)


async def sync_all_bot_commands(bot: Bot, db: Database, settings: Settings) -> None:
    """Set clean public commands globally, and private HR commands only for HR accounts."""
    await bot.set_my_commands(PUBLIC_COMMANDS, scope=BotCommandScopeDefault())

    for admin_id in settings.hr_admin_ids:
        await sync_user_commands(
            bot,
            admin_id,
            HRAccess(is_hr=True, is_super=True, is_owner=True, branch_id=None),
        )

    for member in await db.list_hr_members():
        uid = int(member["user_id"])
        is_owner = settings.is_admin(uid) or member["branch_id"] == "owner"
        is_super = is_owner or member["branch_id"] == "all"
        await sync_user_commands(
            bot,
            uid,
            HRAccess(
                is_hr=True,
                is_super=is_super,
                is_owner=is_owner,
                branch_id=None if is_super else member["branch_id"],
            ),
        )
