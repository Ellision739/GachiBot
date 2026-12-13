from database.legacy import initialize
from database.models import Report
from database.repository import Repository


async def test_chat_settings_and_reports(tmp_path):
    engine, sessions = await initialize(tmp_path)
    repo = Repository(sessions)
    try:
        await repo.toggle(-4)
        chat = await repo.observe_chat(-4, "Group")
        assert chat.active and chat.triggers and chat.is_silent
        await repo.toggle_triggers(-4)
        chat = await repo.observe_chat(-4, "Renamed")
        assert not chat.triggers and chat.is_silent
        await repo.report(12, "hello")
        assert (await repo.lookup(Report, 1)).body == "hello"
        assert tuple(await repo.counts()) == (1, 0, 1)
        await repo.observe_chat(-4, "Renamed", False)
        assert tuple(await repo.counts()) == (0, 0, 1)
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
