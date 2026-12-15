import logging
from pathlib import Path

from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message, FSInputFile

from config import config
from database.ball import observe, forget
from handlers.dialog import relay
from handlers.panel import private_message
from utils.text_utils import display_name
from strings.commands import GachiCommands as Cmd

logger = logging.getLogger(__name__)


class GachiMiddleware(BaseMiddleware):
    async def __call__(self, handler, event: Message, data):
        if not event.from_user:
            return
        repo = data["repo"]
        if (
            event.chat.type == ChatType.PRIVATE
            and event.from_user.id == event.chat.id == config.admin_id
        ):
            if await private_message(event, data["panel"], repo):
                return
        if event.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
            if event.migrate_to_chat_id or (
                event.left_chat_member and event.left_chat_member.id == event.bot.id
            ):
                await repo.observe_chat(event.chat.id, event.chat.title, False)
                await data["panel"].disconnect(event.chat.id)
                await forget(repo, event.chat.id)
                return
            chat = await repo.observe_chat(event.chat.id, event.chat.title)
            if event.left_chat_member:
                await forget(repo, event.chat.id, event.left_chat_member.id)
                if event.from_user.id != event.left_chat_member.id or event.from_user.is_bot:
                    return
            elif not event.sender_chat:
                await observe(repo, event.chat.id, event.from_user)
            for member in event.new_chat_members or ():
                await observe(repo, event.chat.id, member)
            await relay(event, data["panel"])
            data["triggers"] = chat.triggers
            if chat.is_silent and (event.text or "").strip().lower() != Cmd.MUTE:
                return

        # Membership updates have their own greeting and farewell handlers.
        if event.left_chat_member or event.new_chat_members:
            return await handler(event, data)
        if event.from_user.is_bot:
            return

        uid = event.from_user.id
        profile = await repo.user(uid)
        if not profile or not profile.seen:
            if await repo.mark_seen(uid):
                await self.welcome(event)
            profile = await repo.user(uid)
        data["profile"] = profile
        data["name"] = display_name(profile.nickname or event.from_user.first_name)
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
