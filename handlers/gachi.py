import random
from aiogram import Router, F, html
from aiogram.types import (
    Message,
    MessageOriginUser,
    MessageOriginHiddenUser,
    MessageOriginChat,
    MessageOriginChannel,
)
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


def reply_author(message: Message) -> tuple[int | None, str] | None:
    reply = message.reply_to_message
    if reply:
        if reply.sender_chat:
            return None, reply.sender_chat.title or "Анонимный админ"
        if reply.from_user:
            return reply.from_user.id, reply.from_user.first_name
    if message.external_reply:
        origin = message.external_reply.origin
        if isinstance(origin, MessageOriginUser):
            return origin.sender_user.id, origin.sender_user.first_name
        # A display name does not identify a Telegram account.
        if isinstance(origin, MessageOriginHiddenUser):
            return None, origin.sender_user_name
        if isinstance(origin, MessageOriginChat):
            return None, origin.sender_chat.title or "Анонимный админ"
        if isinstance(origin, MessageOriginChannel):
            return None, origin.chat.title or "Канал"
    return None


@router.message(F.text.lower().regexp(rf"^{Cmd.SEX}(?:\s|$)"))
async def sex_handler(message: Message, repo, profile, name):
    author = reply_author(message)
    if not author:
        argument = message.text[len(Cmd.SEX) :].strip()
        if not argument:
            return await message.answer(
                "Не вижу, с кем ты вышел на ринг, buddy. Ответь на сообщение или напиши «гачи секс Имя»."
            )
        mention = next(
            (e.user for e in message.entities or () if e.type == "text_mention" and e.user), None
        )
        if mention:
            author = mention.id, mention.first_name
        else:
            author = await repo.participant_by_name(message.chat.id, argument)
        if not author:
            return await message.answer(
                "Нет такого имени или есть тёзки. Ответь на другое сообщение бойца, buddy."
            )

    s_id = message.from_user.id
    t_id, display = author
    partner = await repo.user(t_id) if t_id is not None else None
    t_name = html.quote(partner.nickname if partner and partner.nickname else display)
    if profile.is_slave:
        phrase = random.choice(phrases.SLAVE_SEX_FAILED).format(target=f"<b>{t_name}</b>")
        return await message.reply(phrase, parse_mode="HTML")

    sender = f"<a href='tg://user?id={s_id}'>{html.quote(name)}</a>"
    target = (
        f"<a href='tg://user?id={t_id}'>{t_name}</a>" if t_id is not None else f"<b>{t_name}</b>"
    )
    pool = phrases.SLAVE_SEX_PHRASES if partner and partner.is_slave else phrases.SEX_PHRASES
    await message.answer(
        random.choice(pool).format(sender=sender, target=target), parse_mode="HTML"
    )
