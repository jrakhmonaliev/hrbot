from __future__ import annotations

import argparse
import asyncio
import logging

import uvicorn
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from bot.access import sync_all_bot_commands
from bot.config import Settings
from bot.database import Database
from bot.handlers import setup_routers
from web.app import create_web_app


async def run_app(web_only: bool = False) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
    logger = logging.getLogger("hr_bot")

    settings = Settings()
    db = Database(settings.db_path)
    await db.connect()

    bot: Bot | None = None
    dp: Dispatcher | None = None

    has_real_token = bool(
        settings.bot_token
        and "YOUR_TELEGRAM_BOT_TOKEN_HERE" not in settings.bot_token
    )

    if not web_only and has_real_token:
        bot = Bot(
            token=settings.bot_token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        dp = Dispatcher(storage=MemoryStorage())
        dp.include_router(setup_routers())
        await sync_all_bot_commands(bot, db, settings)
    elif not web_only:
        logger.warning(
            "BOT_TOKEN is not configured in .env — starting in web-only mode. "
            "Set BOT_TOKEN in .env to enable the Telegram bot."
        )

    web_app = create_web_app(db=db, settings=settings, bot=bot)
    uv_config = uvicorn.Config(
        app=web_app,
        host=settings.web_host,
        port=settings.web_port,
        log_level="info",
    )
    server = uvicorn.Server(uv_config)

    logger.info("Mini App URL:      http://localhost:%s/", settings.web_port)
    logger.info("HR Dashboard URL:  http://localhost:%s/hr", settings.web_port)

    try:
        if bot is not None and dp is not None:
            logger.info("Telegram Bot + Web Server starting concurrently...")
            await asyncio.gather(
                server.serve(),
                dp.start_polling(bot, db=db, settings=settings),
            )
        else:
            await server.serve()
    finally:
        await db.close()
        if bot is not None:
            await bot.session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Intellect Uz & Sirius HR Bot + Mini App")
    parser.add_argument(
        "--web-only",
        action="store_true",
        help="Run only the Telegram Mini App & Web HR Dashboard without starting Telegram polling.",
    )
    args = parser.parse_args()
    asyncio.run(run_app(web_only=args.web_only))


if __name__ == "__main__":
    main()
