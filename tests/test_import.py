import json

import pytest

from database.legacy import initialize, import_once
from database.models import User, Chat, BannedWord


async def test_import(tmp_path):
    for key, data in dict(
        custom_usernames={"2": "fucking slave"},
        seen_ids=[1],
        silent_chats=[-1234567890123],
        ban_words=["test"],
        slave_stats={"2": {"count": 2, "mute_until": "2026-01-01T10:00:00"}},
    ).items():
        (tmp_path / f"{key}.json").write_text(json.dumps(data))
    engine, sessions = await initialize(tmp_path)
    try:
        assert not await import_once(sessions, tmp_path)
        async with sessions() as session:
            user = await session.get(User, 2)
            assert user.is_slave and not user.seen and user.punishment_count == 2
            assert user.muted_until.hour == 10
            assert (await session.get(User, 1)).seen
            assert (await session.get(Chat, -1234567890123)).is_silent
            assert await session.get(BannedWord, "test")
    finally:
        await engine.dispose()


async def test_corrupt_file_can_be_repaired_and_retried(tmp_path):
    path = tmp_path / "seen_ids.json"
    path.write_text("{")
    with pytest.raises(json.JSONDecodeError):
        await initialize(tmp_path)
    assert path.read_text() == "{"
    path.write_text("[42]")
    engine, sessions = await initialize(tmp_path)
    try:
        async with sessions() as session:
            assert (await session.get(User, 42)).seen
    finally:
        await engine.dispose()
