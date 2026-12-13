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
CANCEL = ("Отмена", "home")
FEEDS = {"off": "Выключено", "replies": "Ответы боту", "all": "Все сообщения"}


def available(message):
    return message.content_type in SUPPORTED and not message.has_protected_content


async def begin(message, panel, chat, mode):
    panel.mode = mode
    panel.chat_id = chat.id
    destination = f"{chat.title or 'Группа'} · {chat.id}"
    if mode == "draft":
        text = f"Разовая отправка → {destination}\nПришлите одно сообщение для предпросмотра."
        rows = [[CANCEL]]
    else:
        text = (
            f"🟢 Живой диалог → {destination}\n\n"
            "Ваши сообщения сразу публикуются от имени бота. Для ответа участнику ответьте на копию его сообщения.\n"
            "Выход — /stop или 10 минут бездействия.\n\n"
            f"Входящие — {FEEDS[panel.listen]}. При включении бот предупредит группу."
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


async def input_message(message, panel, repo):
    if panel.mode == "confirm":
        return await message.answer("Подтвердите предпросмотр или нажмите /stop.")
    if not available(message) or message.media_group_id:
        return await message.answer("Отправьте одно сообщение без альбома или защиты копирования.")
    if (message.text or "").startswith("/"):
        return await message.answer("Команды не публикуются. Для выхода нажмите /stop.")
    chat = await destination(message, panel, repo)
    if not chat:
        return
    if panel.mode == "draft":
        copy = await message.copy_to(config.admin_id)
        panel.draft = copy.message_id
        panel.mode = "confirm"
        markup = panel.keyboard([[("Отправить", "publish"), CANCEL]])
        await message.answer(
            f"Опубликовать сообщение выше в «{chat.title}» ({chat.id})?", reply_markup=markup
        )
        return
    params = None
    if message.reply_to_message:
        mid = panel.links.get(message.reply_to_message.message_id)
        if mid is None:
            return await message.answer("Это сообщение не из текущего диалога. Ответ не отправлен.")
        params = ReplyParameters(message_id=mid, allow_sending_without_reply=False)
    await message.copy_to(chat.id, reply_parameters=params)
    panel.touch()


async def publish(message, panel, repo):
    chat = await destination(message, panel, repo)
    if not chat:
        return
    draft = panel.draft
    panel.reset()
    try:
        await message.bot.copy_message(chat.id, config.admin_id, draft)
    except TelegramAPIError:
        return await message.answer("Не удалось подтвердить доставку. Проверьте беседу. /admin")
    await message.edit_text(f"Отправлено в «{chat.title}» ({chat.id}). Открыть /admin")


async def set_feed(message, panel, repo, feed):
    chat = await destination(message, panel, repo)
    if not chat:
        return
    if feed != "off":
        scope = "ответы на сообщения бота" if feed == "replies" else "доступные боту сообщения"
        await message.bot.send_message(
            chat.id,
            f"Владелец подключил живой диалог. Ему будут передаваться {scope} до конца сеанса.",
        )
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
