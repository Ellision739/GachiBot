import random
from time import monotonic
from aiogram import Router, F, html
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    ForceReply,
    Message,
    MessageOriginUser,
    MessageOriginHiddenUser,
    MessageOriginChat,
    MessageOriginChannel,
)
from services.users import mute_time
from strings import phrases
from utils.text_utils import display_name
from strings.commands import GachiCommands as Cmd

router = Router()


@router.message(F.text.lower().startswith(Cmd.NAME))
async def set_name_handler(message: Message, users, profile):
    raw_name = message.text[len(Cmd.NAME) :]
    new_name = " ".join(raw_name.lstrip(" ,.!:").split())

    if not new_name:
        await message.answer("Укажи имя, например: гачи имя Boss of this gym")
        return

    if len(new_name.split()) > 50:
        return await message.answer(
            "Ты имя пишешь или мемуары Dungeon Master’а? Уложись в 50 слов, buddy!"
        )
    updated = await users.rename(message.from_user.id, new_name)
    mute_until = mute_time(updated)
    if mute_until and not mute_time(profile):
        return await message.answer("Oh fuck you, буду звать тебя fucking slave")
    if mute_until:
        phrase = random.choice(phrases.SLAVE_NAME_DENIED).format(until=mute_until)
        await message.reply(phrase)
        return

    await message.answer(f"Понял, буду звать тебя {display_name(new_name)}, buddy!")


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


async def is_name_reply(message: Message, state: FSMContext) -> bool:
    text = message.text.strip().lower()
    if text.startswith("/") or (text.startswith(Cmd.PREFIX) and not text.startswith(Cmd.SEX + " ")):
        return False
    reply = message.reply_to_message
    if not reply or not reply.from_user or reply.from_user.id != message.bot.id:
        return False
    pending = (await state.get_data()).get("partner_prompt")
    return bool(pending and pending[0] == reply.message_id and monotonic() < pending[1])


@router.message(F.text, is_name_reply)
async def complete_partner(message: Message, state: FSMContext, repo, profile, name):
    await state.update_data(partner_prompt=None)
    argument = message.text.strip()
    if argument.lower().startswith(Cmd.SEX + " "):
        argument = argument[len(Cmd.SEX) :].strip()
    await named_partner(message, repo, profile, name, argument)


@router.message(F.text.lower().regexp(rf"^{Cmd.SEX}(?:\s|$)"))
async def sex_handler(message: Message, repo, profile, name, state: FSMContext):
    author = reply_author(message)
    if author:
        return await send_pair(message, repo, profile, name, author)
    argument = message.text[len(Cmd.SEX) :].strip()
    if argument:
        return await named_partner(message, repo, profile, name, argument)

    # A thread ID can point to the root, not the person the user replied to.
    if (
        message.quote
        or message.reply_to_message
        or (message.message_thread_id and not message.is_topic_message)
    ):
        prompt = await message.reply(
            "Бля, buddy, потерял мужика в раздевалке! Как его зовут?",
            reply_markup=ForceReply(selective=True, input_field_placeholder="Имя бойца"),
        )
        await state.update_data(partner_prompt=(prompt.message_id, monotonic() + 120))
        return
    await message.answer("Ответь на сообщение бойца или напиши «гачи секс (имя)».")


async def named_partner(message, repo, profile, name, argument):
    if not 1 <= len(argument.split()) <= 50 or "\n" in argument:
        return await message.answer("Укажи одного бойца, buddy")
    mention = next(
        (e.user for e in message.entities or () if e.type == "text_mention" and e.user), None
    )
    if mention:
        author = mention.id, mention.first_name
    else:
        matches = await repo.participants_by_name(message.chat.id, argument)
        if len(matches) > 1:
            return await message.answer(
                "В зале есть несколько таких boy next door. Ответь на свежее сообщение бойца, buddy."
            )
        # An explicit name can be used as plain text, never as a guessed account.
        author = matches[0] if matches else (None, argument)
    await send_pair(message, repo, profile, name, author)


async def send_pair(message, repo, profile, name, author):
    s_id = message.from_user.id
    t_id, display = author
    partner = await repo.user(t_id) if t_id is not None else None
    t_name = html.quote(display_name(partner.nickname if partner and partner.nickname else display))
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
