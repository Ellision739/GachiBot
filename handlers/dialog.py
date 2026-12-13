from aiogram.exceptions import TelegramAPIError
from aiogram.types import ReplyParameters

from config import config
from database.models import Chat

SUPPORTED = {
    "text",
    "photo",
    "video",
    "voice",
    "audio",
    "document",
    "animation",
    "sticker",
    "video_note",
}
FEEDS = {
    "off": "Выключено",
    "replies": "Только ответы на сообщения бота",
    "all": "Все доступные сообщения группы",
}


def available(message):
    return message.content_type in SUPPORTED and not message.has_protected_content


async def begin(message, panel, chat, mode):
    panel.mode = mode
    panel.chat_id = chat.id
    destination = f"{chat.title or 'Группа'} · {chat.id}"
    if mode == "draft":
        text = f"Разовая отправка → {destination}\nСледующее сообщение сразу уйдёт в эту беседу."
        rows = [[("Отмена", "chat", chat.id)]]
    else:
        text = (
            f"🟢 Живой диалог → {destination}\n\n"
            "Ваши сообщения сразу публикуются от имени бота. Для ответа участнику ответьте на копию его сообщения.\n"
            "Выход — /stop или 10 минут бездействия.\n\n"
            f"Входящие — {FEEDS[panel.listen]}."
        )
        rows = [[(label, "feed", key)] for key, label in FEEDS.items() if key != panel.listen]
        rows.append([("Сменить беседу", "chats", 0), ("Выйти", "home")])
    await message.edit_text(text, reply_markup=panel.keyboard(rows))


async def destination(message, panel, repo):
    chat = await repo.lookup(Chat, panel.chat_id)
    if chat and chat.active:
        return chat
    panel.reset()
    await message.answer("Группа недоступна. Сеанс закрыт. /admin")


async def input_message(message, panel, repo) -> int | None:
    if not available(message) or message.media_group_id:
        await message.answer("Отправьте одно сообщение без альбома или защиты копирования.")
        return
    if (message.text or "").startswith("/"):
        await message.answer("Команды не публикуются. Для выхода нажмите /stop.")
        return
    chat = await destination(message, panel, repo)
    if not chat:
        return
    if panel.mode == "draft":
        panel.reset()
        await message.copy_to(chat.id)
        return chat.id
    params = None
    if message.reply_to_message:
        mid = panel.links.get(message.reply_to_message.message_id)
        if mid is None:
            await message.answer("Это сообщение не из текущего диалога. Ответ не отправлен.")
            return
        params = ReplyParameters(message_id=mid, allow_sending_without_reply=False)
    await message.copy_to(chat.id, reply_parameters=params)
    panel.touch()


async def set_feed(message, panel, repo, feed):
    chat = await destination(message, panel, repo)
    if not chat:
        return
    panel.listen = feed
    await begin(message, panel, chat, "live")


async def relay(message, panel):
    if panel.chat_id != message.chat.id or panel.listen == "off":
        return
    async with panel.lock:
        if (
            panel.mode != "live"
            or panel.chat_id != message.chat.id
            or panel.expired()
            or panel.listen == "off"
            or not available(message)
            or message.from_user.is_bot
        ):
            return
        original = message.reply_to_message
        if panel.listen == "replies" and not (
            original and original.from_user and original.from_user.id == message.bot.id
        ):
            return
        try:
            heading = await message.bot.send_message(
                config.admin_id,
                f"↙ {message.chat.title} · {message.chat.id}\n{message.from_user.full_name}",
            )
            copy = await message.copy_to(config.admin_id)
            for item in (heading, copy):
                panel.links[item.message_id] = message.message_id
            while len(panel.links) > 200:
                panel.links.pop(next(iter(panel.links)))
        except TelegramAPIError:
            panel.listen = "off"
