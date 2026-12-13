from aiogram import Router, F, html
from aiogram.types import Message
from strings.commands import GachiCommands as Cmd
from strings import phrases
import asyncio
import json
from pathlib import Path
from config import ROOT, config
from utils.text_utils import chunks
import random

router = Router()


@router.message(F.text.lower() == Cmd.HELP)
async def help_cmd(message: Message):
    await message.answer(
        "В круглых скобках указаны обязательные параметры, в квадратных - необязательные. "
        "Сами скобки писать не нужно.\n\n"
        "Ответы от бота:\n"
        "гачи шар, (вопрос) — ответ на вопрос\n"
        "гачи аудио/видео/флекс — гачиконтент\n"
        "гачи цитата — гачицитата\n\n"
        'гачи имя [текст] — бот будет называть тебя так, как в блоке "текст"\n'
        "гачи секс (юзер) — заняться гачи сексом с участником\n"
        "Для администраторов бесед (боту нужна админка для этого):\n"
        "гачи кик (юзер) — кик человека\n"
        "гачи помолчи — бот молчит, пока не будет использована та же команда\n\n"
        "Прочее:\n"
        "Бот имеет скрытые триггеры на различные слова\n"
        "гачи баг (текст бага) — баг-репорт или просто связь с разрабом"
    )


@router.message(F.text.lower() == Cmd.UPDATES)
async def show_updates(message: Message):
    path = Path(config.data_dir) / "updates.json"
    if not path.exists():
        path = ROOT / "strings" / "updates.json"
    try:
        current_updates = json.loads(await asyncio.to_thread(path.read_bytes))
    except (OSError, ValueError):
        current_updates = []

    if (
        not isinstance(current_updates, list)
        or not current_updates
        or not all(
            isinstance(item, dict) and {"id", "date", "title", "description"} <= item.keys()
            for item in current_updates[:5]
        )
    ):
        return await message.answer("Пока обновлений не завезли, buddy.")

    text = "<b>GachiBot: Журнал обновлений</b>\n\n"

    # Берем последние 5 обновлений для вывода
    for upd in current_updates[:5]:
        upd = {k: html.quote(str(v)) for k, v in upd.items()}
        text += (
            f"Версия <b>{upd['id']}</b> ({upd['date']})\n"
            f"<i>{upd['title']}</i>\n"
            f"{upd['description']}\n"
            f"--------------------------------------------------------------\n"
        )

    text += "♂ Stay tuned for more performance ♂"
    if len(text.encode("utf-16-le")) <= 8192:
        return await message.answer(text, parse_mode="HTML")
    from html import unescape

    plain = text.replace("<b>", "").replace("</b>", "").replace("<i>", "").replace("</i>", "")
    for part in chunks(unescape(plain)):
        await message.answer(part)


TRANSLATION = str.maketrans("abekmhopctyx", "авекмнорстух")


def normalize_text(text: str) -> str:
    return text.lower().translate(TRANSLATION)


TRIGGERS = {normalize_text(key): value for key, value in Cmd.ALL_TRIGGERS.items()}
APOLOGIES = tuple(map(normalize_text, Cmd.TRIGGERS_APOLOGY))


@router.message(F.new_chat_members)
async def welcome(message: Message):
    for user in message.new_chat_members:
        name = user.first_name
        await message.answer(random.choice(phrases.JOIN_PHRASES).format(username=name))


@router.message(F.left_chat_member)
async def farewell(message: Message):
    name = message.left_chat_member.first_name
    await message.answer(random.choice(phrases.LEAVE_PHRASES).format(username=name))


@router.message(F.text)
async def text_triggers(message: Message, name, triggers=True):
    if not triggers:
        return
    raw_text = message.text.lower()

    msg_normalized = normalize_text(raw_text)

    for key, action in TRIGGERS.items():
        if key in msg_normalized:
            response = action(name) if callable(action) else action
            return await message.reply(response)

    if any(word in msg_normalized for word in APOLOGIES):
        return await message.reply(f"Sorry for what, {name}?")
