import pytest

from database.legacy import initialize
from database.repository import Repository
from services.users import Users


@pytest.mark.asyncio
async def test_data_manager_flow(tmp_path):
    engine, sessions = await initialize(tmp_path)
    try:
        test_user_id = 999
        storage = Repository(sessions)

        await Users(storage).rename(test_user_id, "Test Slave")

        assert (await storage.user(test_user_id)).nickname == "Test Slave"
    finally:
        await engine.dispose()
