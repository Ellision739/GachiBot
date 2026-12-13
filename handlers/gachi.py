import random
from aiogram import Router, F, html
from aiogram.types import Message
from services.users import mute_time
from strings import phrases
from strings.commands import GachiCommands as Cmd

router = Router()


@router.message(F.text.lower().startswith(Cmd.NAME))
async def set_name_handler(message: Message, users, profile):
    raw_name = message.text[len(Cmd.NAME) :]
    new_name = raw_name.lstrip(" ,.!:").strip()

    if not new_name:
        await message.answer("Укажи имя, например: гачи имя Работяга")
        return

    if len(new_name) > 128:
        return await message.answer("Имя слишком длинное, максимум 128 символов.")
    updated = await users.rename(message.from_user.id, new_name)
    mute_until = mute_time(updated)
    if mute_until and not mute_time(profile):
        return await message.answer(
            f"Oh fuck you, буду звать тебя fucking slave. Мут до {mute_until}."
        )
    if mute_until:
        phrase = random.choice(phrases.SLAVE_NAME_DENIED).format(
            until=mute_until, user_id=message.from_user.id
        )
        await message.reply(phrase)
        return

    await message.answer(f"Понял, буду звать тебя {new_name}, buddy!")


@router.message(F.text.lower().startswith(Cmd.SEX))
async def sex_handler(message: Message, repo, profile, name):
    if not message.reply_to_message or not message.reply_to_message.from_user:
        return await message.answer("Чтобы совершить акт, ответь на сообщение партнера!")

    s_id = message.from_user.id
    t_id = message.reply_to_message.from_user.id

    partner = await repo.user(t_id)
    t_name = (
        partner.nickname
        if partner and partner.nickname
        else message.reply_to_message.from_user.first_name
    )
    if profile.is_slave:
        target = f"<b>{html.quote(t_name)}</b>"

        phrase = random.choice(phrases.SLAVE_SEX_FAILED).format(target=target)
        await message.reply(phrase, parse_mode="HTML")
        return

    s_name = name

    sender = f"<a href='tg://user?id={s_id}'>{html.quote(s_name)}</a>"
    target = f"<a href='tg://user?id={t_id}'>{html.quote(t_name)}</a>"

    # Если ЦЕЛЬ — слэйв (его доминируют)
    if partner and partner.is_slave:
        phrase = random.choice(phrases.SLAVE_SEX_PHRASES).format(sender=sender, target=target)
    else:
        phrase = random.choice(phrases.SEX_PHRASES).format(sender=sender, target=target)

    await message.answer(phrase, parse_mode="HTML")
