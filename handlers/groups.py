from database.ball import forget
from aiogram import Router, F
from aiogram.types import ChatMemberUpdated

router = Router()


@router.my_chat_member(F.chat.type.in_({"group", "supergroup"}))
async def membership(event: ChatMemberUpdated, repo, panel):
    member = event.new_chat_member
    active = member.status in {"member", "administrator", "creator"} or (
        member.status == "restricted" and member.is_member and member.can_send_messages
    )
    await repo.observe_chat(event.chat.id, event.chat.title, active)
    if not active:
        await panel.disconnect(event.chat.id)
        await forget(repo, event.chat.id)
