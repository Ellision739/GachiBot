from aiogram import Router, F, html
from aiogram.types import Message
from strings.commands import GachiCommands as Cmd
from strings import phrases
from strings.updates import UPDATES
from utils.text_utils import chunks
import random

router = Router()


@router.message(F.text.lower() == Cmd.HELP)
async def help_cmd(message: Message):
    await message.answer(
        "♂ Добро пожаловать в качалку, buddy! ♂\n\n"
        "гачи шар, вопрос — спроси шар или предложи варианты через «или»\n"
        "гачи аудио / видео / флекс — гачиконтент\n"
        "гачи цитата — гачицитата\n"
        "гачи имя Работяга — задай себе имя\n"
        "гачи секс — ответь на сообщение партнёра\n"
        "гачи помолчи — выключи или снова включи ответы в беседе. Доступно всем, кроме слэйвов.\n\n"
        "Для администраторов бесед (боту нужна админка для этого):\n"
        "гачи кик — ответь на сообщение участника, чтобы удалить его из беседы\n\n"
        "Прочее:\n"
        "гачи обнова — журнал обновлений\n"
        "гачи баг и описание — отправь сообщение разработчику\n"
        "А ещё у меня есть скрытые триггеры. Удачи, buddy!"
    )


@router.message(F.text.lower() == Cmd.UPDATES)
async def show_updates(message: Message):
    text = "<b>GachiBot: Журнал обновлений</b>\n\n"

    # Берем последние 5 обновлений для вывода
    for upd in UPDATES[:5]:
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
