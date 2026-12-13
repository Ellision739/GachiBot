import random
import re
import os
from aiogram import Router, F, html
from aiogram.types import Message, FSInputFile
from data_manager import db
from services import vk_service
from utils import text_utils
from strings import phrases
from services.vk_service import vk_service
from strings.commands import GachiCommands as Cmd

router = Router()

@router.message(F.text.lower().contains(" или "))
async def choice_handler(message: Message):
    if Cmd.BALL in message.text.lower():
        text = message.text.lower().replace("гачи шар", "").strip()
        options = [opt.strip() for opt in text.split(" или ") if opt.strip()]
        if len(options) >= 2:
            chosen = random.choice(options).replace("?", "")
            await message.reply(random.choice(phrases.CHOICE_PHRASES).format(chosen))


@router.message(F.text.lower().contains(Cmd.BALL))
async def gachi_ball(message: Message):
    msg = message.text.lower()

    if re.search(r"да\?$", msg): return await message.reply("пизда!")
    if re.search(r"да$", msg): return await message.reply("пизда")

    triggers = ["почему", "зачем", "как", "где", "кто", "когда", "насколько", "сколько", "хочешь", "поговори",
                "расскажи", "ты", "что", "какой", "откуда", "чей"]
    for tr in triggers:
        if tr in msg:
            if tr in ["когда", "насколько", "сколько", "во сколько"]:
                await message.reply(text_utils.dynamic_response(tr))
            elif tr == "чей" and random.random() < 0.5:
                who_list = phrases.SHAR_PHRASES.get("кто", ["какой-то jabroni"])
                person = random.choice(who_list)

                templates = [
                    f"Обладатель — {person}",
                    f"Это принадлежит {person}",
                    f"Хозяин этого — {person}",
                    f"Собственность {person}"
                ]
                await message.reply(random.choice(templates))
            else:
                await message.reply(random.choice(phrases.SHAR_PHRASES.get(tr, phrases.SHAR_PHRASES[""])))
            return

    # Если просто шар
    await message.reply(random.choice(phrases.SHAR_PHRASES[""]))


@router.message(F.text.lower().startswith(Cmd.NAME))
async def set_name_handler(message: Message):
    mute_until = db.get_mute_time(message.from_user.id)
    if mute_until:
        phrase = random.choice(phrases.SLAVE_NAME_DENIED).format(
            until=mute_until,
            user_id=message.from_user.id
        )
        await message.reply(phrase)
        return

    raw_name = message.text[len(Cmd.NAME):]
    new_name = raw_name.lstrip(" ,.!:").strip()

    if not new_name:
        await message.answer("Укажи имя, например: гачи имя Работяга")
        return

    if any(bad.lower() in new_name.lower() for bad in db.ban_words):
        db.custom_usernames[message.from_user.id] = "fucking slave"
        await db.save_data("usernames")
        await message.answer("Oh fuck you, буду звать тебя fucking slave")
    else:
        db.custom_usernames[message.from_user.id] = new_name
        await db.save_data("usernames")
        await message.answer(f"Понял, буду звать тебя {new_name}, buddy!")


@router.message(F.text.lower().startswith(Cmd.QUOTE))
async def gachi_quote(message: Message):
    text, photo = await vk_service.get_random_quote(vk_service.QUOTE_GROUP)
    if photo:
        await message.answer_photo(photo, caption=text)
    else:
        await message.answer(text)


@router.message(F.text.lower().startswith(Cmd.SEX))
async def sex_handler(message: Message):
    if not message.reply_to_message or not message.reply_to_message.from_user:
        return await message.answer("Чтобы совершить акт, ответь на сообщение партнера!")

    s_id = message.from_user.id
    t_id = message.reply_to_message.from_user.id

    # ПРОВЕРКА: Если атакующий — слэйв
    if db.custom_usernames.get(s_id) == "fucking slave":
        t_name = db.custom_usernames.get(t_id, message.reply_to_message.from_user.first_name)
        target = f"<b>{html.quote(t_name)}</b>"

        phrase = random.choice(phrases.SLAVE_SEX_FAILED).format(target=target)
        await message.reply(phrase, parse_mode="HTML")
        return

    s_name = db.custom_usernames.get(s_id, message.from_user.first_name)
    t_name = db.custom_usernames.get(t_id, message.reply_to_message.from_user.first_name)

    sender = f"<a href='tg://user?id={s_id}'>{html.quote(s_name)}</a>"
    target = f"<a href='tg://user?id={t_id}'>{html.quote(t_name)}</a>"

    # Если ЦЕЛЬ — слэйв (его доминируют)
    if db.custom_usernames.get(t_id) == "fucking slave":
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
    all_songs = [f for f in os.listdir(music_dir) if f.endswith('.mp3')]
    random_song = random.choice(all_songs)
    path = os.path.join(music_dir, random_song)

    await message.answer_audio(
        FSInputFile(path)
    )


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
        await message.answer(f'Держи, buddy: {flex_data}')
    else:
        await message.answer("Флекс отменяется, раздевалка закрыта.")