import asyncio
from datetime import datetime, timedelta

import pytest

from database.legacy import initialize
from database.repository import Repository
from services.users import Users, SLAVE, mute_time


@pytest.fixture
async def repo(tmp_path):
    engine, sessions = await initialize(tmp_path)
    try:
        yield Repository(sessions)
    finally:
        await engine.dispose()


async def test_atomic_updates(repo):
    assert sorted(await asyncio.gather(repo.mark_seen(1), repo.mark_seen(1))) == [False, True]
    await asyncio.gather(repo.toggle(-1), repo.toggle(-1))
    assert not await repo.silent(-1)


async def test_moderation(repo):
    users = Users(repo)
    assert not (await users.rename(5, SLAVE)).is_slave
    await users.rename(1, "Buddy")
    await asyncio.gather(users.punish(1), users.punish(1))
    user = await users.rename(1, "New")
    assert user.punishment_count == 2 and mute_time(user)
    assert user.nickname == SLAVE and user.is_slave
    assert (await users.rename(2, "BUDDY")).is_slave
    async with repo.write() as session:
        (await repo.get_or_create(session, 1)).muted_until = datetime.now() - timedelta(seconds=1)
    assert not (await users.rename(1, "New")).is_slave


async def test_prohibited_name_starts_timer_once(repo):
    users = Users(repo)
    first = await users.rename(5, "ШаМаН")
    assert first.is_slave and first.punishment_count == 1 and mute_time(first)
    second = await users.rename(5, "Buddy")
    assert second.nickname == SLAVE and second.muted_until == first.muted_until
    assert second.punishment_count == 1
