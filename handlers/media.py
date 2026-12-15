import random
from pathlib import Path

from aiogram import Router, F
from aiogram.types import Message, FSInputFile, LinkPreviewOptions
from aiogram.exceptions import TelegramBadRequest

from config import config
from services.vk_service import VkService
from strings.commands import GachiCommands as Cmd
from utils.text_utils import chunks

router = Router()


@router.message(F.text.lower().startswith(Cmd.QUOTE))
async def gachi_quote(message: Message, vk: VkService):
    text, photo = await vk.quote()
    if photo:
        caption = text if len(text.encode("utf-16-le")) <= 2048 else None
        try:
            await message.answer_photo(photo, caption=caption)
        except TelegramBadRequest:
            text = text or "Не удалось загрузить фото."
        else:
            if caption is not None:
                return
    for part in chunks(text):
        await message.answer(part)


@router.message(F.text.lower().startswith(Cmd.AUDIO))
async def audio_cmd(message: Message):
    folder = Path(config.music_dir)
    songs = [p for p in folder.glob("*") if p.suffix.lower() == ".mp3" and p.is_file()]
    if not songs:
        return await message.answer("В папке с музыкой нет MP3, Master.")
    await message.answer("Держи, buddy")
    await message.answer_audio(FSInputFile(random.choice(songs)))


@router.message(F.text.lower().startswith(Cmd.VIDEO))
async def video_cmd(message: Message, vk: VkService):
    await message.answer(
        await vk.video(vk.VIDEO_GROUP) or "Босс качалки скрыл все записи.",
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )


@router.message(F.text.lower().startswith(Cmd.FLEX))
async def flex_cmd(message: Message, vk: VkService):
    await message.answer(
        await vk.video(vk.FLEX_GROUP) or "Флекс отменяется, раздевалка закрыта.",
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )
