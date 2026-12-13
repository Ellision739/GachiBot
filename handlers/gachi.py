import random
import os
from aiogram import Router, F, html
from aiogram.types import Message, FSInputFile
from services.users import mute_time
from strings import phrases
from services.vk_service import vk_service
from strings.commands import GachiCommands as Cmd

router = Router()


@router.message(F.text.lower().startswith(Cmd.NAME))
async def set_name_handler(message: Message, users):
    raw_name = message.text[len(Cmd.NAME) :]
    new_name = raw_name.lstrip(" ,.!:").strip()

    if not new_name:
        await message.answer("Укажи имя, например: гачи имя Работяга")
        return

    if len(new_name) > 128:
        return await message.answer("Имя слишком длинное, максимум 128 символов.")
    updated = await users.rename(message.from_user.id, new_name)
    mute_until = mute_time(updated)
    if mute_until:
        phrase = random.choice(phrases.SLAVE_NAME_DENIED).format(
            until=mute_until, user_id=message.from_user.id
        )
        await message.reply(phrase)
        return

    if updated.is_slave:
        await message.answer("Oh fuck you, буду звать тебя fucking slave")
    else:
        await message.answer(f"Понял, буду звать тебя {new_name}, buddy!")


@router.message(F.text.lower().startswith(Cmd.QUOTE))
async def gachi_quote(message: Message):
    text, photo = await vk_service.get_random_quote(vk_service.QUOTE_GROUP)
    if photo:
        await message.answer_photo(photo, caption=text)
    else:
        await message.answer(text)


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


@router.message(F.text.lower().startswith(Cmd.AUDIO))
async def audio_cmd(message: Message):
    music_dir = "music"

    if not os.path.exists(music_dir) or not os.listdir(music_dir):
        return await message.answer("В папке 'music' пусто! Закинь туда свои mp3, Master.")

    await message.answer("Держи, buddy")

    # Случайный файл из папки
    all_songs = [f for f in os.listdir(music_dir) if f.endswith(".mp3")]
    random_song = random.choice(all_songs)
    path = os.path.join(music_dir, random_song)

    await message.answer_audio(FSInputFile(path))


@router.message(F.text.lower().startswith(Cmd.VIDEO))
async def video_cmd(message: Message):
    _, video_data = await vk_service.get_video_content(vk_service.VIDEO_GROUP)

    if video_data:
        await message.answer(f"Держи, buddy: {video_data}")
    else:
        await message.answer("Босс качалки скрыл все записи.")


@router.message(F.text.lower().startswith(Cmd.FLEX))
async def flex_cmd(message: Message):
    _, flex_data = await vk_service.get_video_content(vk_service.FLEX_GROUP)

    if flex_data:
        await message.answer(f"Держи, buddy: {flex_data}")
    else:
        await message.answer("Флекс отменяется, раздевалка закрыта.")
