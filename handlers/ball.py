from aiogram import Router, F
from aiogram.types import Message

from services.ball import answer
from strings.commands import GachiCommands as Cmd

router = Router()


@router.message(F.text.lower().regexp(rf"^{Cmd.BALL}\b"))
async def gachi_ball(message: Message, repo):
    result = await answer(
        repo, message.chat.id, message.text[len(Cmd.BALL) :], asker=message.from_user.id
    )
    await message.reply(result)
