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
