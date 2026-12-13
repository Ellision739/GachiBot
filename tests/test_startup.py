from unittest.mock import AsyncMock, patch

import pytest
from aiogram.exceptions import TelegramUnauthorizedError

from main import poll


async def test_invalid_token_fails_without_exposing_credentials():
    error = TelegramUnauthorizedError(method=None, message="secret")
    dp = AsyncMock()
    with patch("main.Bot.delete_webhook", side_effect=error):
        with pytest.raises(SystemExit, match="BOT_TOKEN") as exc:
            await poll(dp, None)
    assert "secret" not in str(exc.value)
    dp.start_polling.assert_not_awaited()
