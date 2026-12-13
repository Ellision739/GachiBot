import random
from aiogram import Router, F
from aiogram.types import Message
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramAPIError
from services.users import mute_time
from utils.text_utils import chunks
from config import config
from strings import phrases
from strings.commands import GachiCommands as Cmd

router = Router()

SELF_KICK = (
    "Ты кого из качалки выгнать решил, jabroni?! Я тут ♂Boss of this gym♂!",
    "Меня кикнуть?! Ты, блядь, дверью ошибся. Leather Club двумя кварталами ниже!",
    "Руки от кнопки убрал, слэйв! Кто тебя страховать будет, Шаман?!",
)


async def can_kick(message: Message) -> bool:
    if (
        message.chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}
        or message.sender_chat
        or not message.from_user
    ):
        return False
    try:
        member = await message.chat.get_member(message.from_user.id)
    except TelegramAPIError:
        return False
    return member.status == ChatMemberStatus.CREATOR or (
        member.status == ChatMemberStatus.ADMINISTRATOR and member.can_restrict_members
    )


@router.message(F.text.lower().strip() == Cmd.MUTE)
async def silent_mode(message: Message, repo, profile):
    if message.chat.type == ChatType.PRIVATE:
        return await message.reply("В личке мы с тобой вдвоём, buddy. Тишиной командуй в качалке!")
    if message.chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        return
    if message.sender_chat:
        return await message.reply("Сними маску, buddy! Напиши от своего имени.")

    if profile.is_slave:
        return await message.reply(
            "Fucking slave не имеет права голоса! Твоё дело — слушаться, а не командовать тишиной."
        )

    if await repo.toggle(message.chat.id):
        await message.answer("Понял, молчу")
    else:
        await message.answer("Гачибот снова будет радовать работяг!")


@router.message(F.text.lower().strip() == Cmd.KICK)
async def kick_handler(message: Message, name):
    target = message.reply_to_message
    if target and target.from_user and target.from_user.id == message.bot.id:
        return await message.reply(random.choice(SELF_KICK))
    if message.chat.type == ChatType.PRIVATE:
        return await message.reply("Кого тут кикать, buddy? Нас двое, а я остаюсь. Иди в беседу!")
    if not await can_kick(message):
        return await message.reply("Сначала получи у босса право вышибать из качалки, buddy!")
    if (
        not message.reply_to_message
        or not message.reply_to_message.from_user
        or message.reply_to_message.sender_chat
    ):
        return await message.answer("Укажи пользователя ответом на его сообщение!")

    try:
        await message.chat.ban(message.reply_to_message.from_user.id)
        await message.chat.unban(message.reply_to_message.from_user.id)

        await message.answer(f"{name} удалил факен слэйва из беседы.")
    except TelegramAPIError:
        await message.answer(random.choice(phrases.GACHI_ERRORS))


@router.message(F.text.lower().startswith(Cmd.BUG))
async def bug_report(message: Message, bot, profile, name):
    mute_until = mute_time(profile)
    if mute_until:
        phrase = random.choice(phrases.SLAVE_BUG_DENIED).format(
            name=name,
            until=mute_until,
            user_id=message.from_user.id,
        )
        await message.reply(phrase)
        return

    raw_bug_text = message.text[len(Cmd.BUG) :]
    bug_text = raw_bug_text.lstrip(" ,.!:").strip()

    if not bug_text:
        return await message.answer("Опиши баг, buddy! Например: гачи баг не работает флекс")

    for part in chunks(f"Новый баг от {name} (ID: {message.from_user.id}):\n{bug_text}"):
        await bot.send_message(config.admin_id, part)
    await message.answer("Отправлено главному данжен мастеру!")


@router.message(F.text.lower().strip() == Cmd.BAN)
async def gachi_ban(message: Message, users):
    if message.from_user.id != config.admin_id:
        return await message.answer("Доступно только главному данжен мастеру")

    if (
        not message.reply_to_message
        or not message.reply_to_message.from_user
        or message.reply_to_message.sender_chat
    ):
        return await message.answer("Укажи пользователя ответом на его сообщение!")

    target_id = message.reply_to_message.from_user.id
    target = await users.punish(target_id)
    await message.answer(
        f"Dungeon Master вынес вердикт: fucking slave! Имя и баг-репорты под замком до {mute_time(target)}."
    )
