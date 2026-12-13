import pytest


@pytest.mark.asyncio
async def test_data_manager_flow(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from data_manager import GachiDataManager

    storage = GachiDataManager()
    test_user_id = 999
    storage.custom_usernames[test_user_id] = "Test Slave"

    await storage.save_data("usernames")

    assert GachiDataManager().custom_usernames[test_user_id] == "Test Slave"
