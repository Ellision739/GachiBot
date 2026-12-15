from database.legacy import initialize
from database.repository import Repository


async def test_chat_settings(tmp_path):
    engine, sessions = await initialize(tmp_path)
    repo = Repository(sessions)
    try:
        await repo.toggle(-4)
        chat = await repo.observe_chat(-4, "Group")
        assert chat.active and chat.triggers and chat.is_silent
        await repo.toggle_triggers(-4)
        chat = await repo.observe_chat(-4, "Renamed")
        assert not chat.triggers and chat.is_silent
        assert tuple(await repo.counts()) == (1, 0)
        await repo.observe_chat(-4, "Renamed", False)
        assert tuple(await repo.counts()) == (0, 0)
    finally:
        await engine.dispose()


async def test_chat_participants_and_history(tmp_path):
    from types import SimpleNamespace
    from database.ball import observe, forget, draw, names

    engine, sessions = await initialize(tmp_path)
    repo = Repository(sessions)
    try:
        for uid, cid in [(1, -1), (2, -2), (3, -1)]:
            await observe(repo, cid, SimpleNamespace(id=uid, first_name=str(uid), is_bot=uid == 3))
        async with sessions() as session:
            assert await names(session, -1) == ["1"]
        await forget(repo, -1, 1)
        for i in range(7):
            assert await draw(repo, -1, "test", lambda recent, _: (str(i), len(recent))) == min(
                i, 5
            )
        await engine.dispose()
        engine, sessions = await initialize(tmp_path)
        repo = Repository(sessions)
        for cid, category, expected in [
            (-1, "test", ["6", "5", "4", "3", "2"]),
            (-1, "other", []),
            (-2, "test", []),
        ]:
            assert await draw(repo, cid, category, lambda recent, _: ("a", recent)) == expected
        async with sessions() as session:
            assert not await names(session, -1)
    finally:
        await engine.dispose()


async def test_public_handles_are_scoped_and_updated(tmp_path):
    from types import SimpleNamespace
    from database.ball import observe, names, forget

    engine, sessions = await initialize(tmp_path)
    repo = Repository(sessions)
    try:
        for uid, cid, handle in [
            (1, -1, "Asker"),
            (2, -2, "Other"),
            (3, -1, "Buddy"),
            (4, -1, None),
        ]:
            await observe(
                repo, cid, SimpleNamespace(id=uid, first_name="B", username=handle, is_bot=False)
            )
        async with sessions() as session:
            assert await names(session, -1, 1, True) == ["@Buddy"]
        assert not await repo.participants_by_name(-1, "@Other")
        await observe(repo, -1, SimpleNamespace(id=3, first_name="B", username=None, is_bot=False))
        assert not await repo.participants_by_name(-1, "@Buddy")
        await forget(repo, -1, 3)
        async with sessions() as session:
            assert await names(session, -1, 1, True) == []
    finally:
        await engine.dispose()
