import logging
from pathlib import Path

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message, FSInputFile

from strings.commands import GachiCommands as Cmd

logger = logging.getLogger(__name__)


class GachiMiddleware(BaseMiddleware):
    async def __call__(self, handler, event: Message, data):
        if not event.from_user:
            return
        repo = data["repo"]
        if await repo.silent(event.chat.id) and (event.text or "").strip().lower() != Cmd.MUTE:
            return

        uid = event.from_user.id
        profile = await repo.user(uid)
        if not profile or not profile.seen:
            if await repo.mark_seen(uid):
                await self.welcome(event)
            profile = await repo.user(uid)
        data["profile"] = profile
        data["name"] = profile.nickname or event.from_user.first_name
        return await handler(event, data)

    @staticmethod
    async def welcome(message):
        try:
            await message.answer(f'Welcome to the club, buddy! Напиши "{Cmd.HELP}".')
            photo = Path(__file__).with_name("Gachi privetstvie.jpg")
            if photo.is_file():
                await message.answer_photo(FSInputFile(photo))
        except (TelegramAPIError, OSError) as exc:
            logger.warning("Не удалось отправить приветствие: %s", type(exc).__name__)
