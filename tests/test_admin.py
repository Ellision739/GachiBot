from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from handlers.admin import can_manage


@pytest.mark.parametrize(
    "role,restrict,mute,kick",
    [
        ("member", False, False, False),
        ("administrator", False, True, False),
        ("administrator", True, True, True),
        ("creator", False, True, True),
    ],
)
async def test_rights(role, restrict, mute, kick):
    member = SimpleNamespace(status=role, can_restrict_members=restrict)
    chat = SimpleNamespace(type="supergroup", get_member=AsyncMock(return_value=member))
    message = SimpleNamespace(chat=chat, sender_chat=None, from_user=SimpleNamespace(id=2))
    assert await can_manage(message) == mute
    assert await can_manage(message, kick=True) == kick
    message.sender_chat = chat
    assert not await can_manage(message, kick=True)
