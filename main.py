import asyncio
import logging
from logging.handlers import RotatingFileHandler

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramUnauthorizedError
from aiogram.utils.token import TokenValidationError

from config import config
from database.legacy import initialize
from database.repository import Repository
from handlers import admin, ball, common, gachi, groups, media, panel
from middlewares import GachiMiddleware
from services.users import Users
from services.panel import Panel
from services.vk_service import VkService


def create_dispatcher(repo):
    dp = Dispatcher(repo=repo, users=Users(repo), panel=Panel())
    dp.message.outer_middleware(GachiMiddleware())
    dp.include_routers(
        panel.router,
        groups.router,
        admin.router,
        ball.router,
        gachi.router,
        media.router,
        common.router,
    )
    return dp


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            RotatingFileHandler("bot_log.log", maxBytes=5_000_000, backupCount=3, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
    engine, sessions = await initialize(config.data_dir)
    try:
        dp = create_dispatcher(Repository(sessions))
        vk = VkService()
        with vk.http:
            await poll(dp, vk)
    finally:
        await engine.dispose()


async def poll(dp, vk):
    try:
        async with Bot(token=config.bot_token.get_secret_value()) as bot:
            await bot.delete_webhook(drop_pending_updates=True)
            await dp.start_polling(bot, vk=vk, close_bot_session=False)
    except (TelegramUnauthorizedError, TokenValidationError):
        raise SystemExit(
            "Telegram не принял BOT_TOKEN. Проверьте токен своего бота в @BotFather, "
            "обновите .env и перезапустите бота. Переменная окружения BOT_TOKEN "
            "имеет приоритет над .env."
        ) from None


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Бот остановлен.")
