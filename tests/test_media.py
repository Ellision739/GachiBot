from unittest.mock import AsyncMock, Mock

from requests import Timeout

from handlers.media import audio_cmd, gachi_quote
from config import config
from services.vk_service import VkService
from utils.text_utils import chunks


async def test_vk(monkeypatch):
    vk = VkService()
    method = Mock(side_effect=Timeout("secret"))
    monkeypatch.setattr(vk.api, "method", method)
    text, photo = await vk.quote()
    assert "secret" not in text and not photo
    method.side_effect = None
    method.return_value = {
        "items": [{"text": "quote", "attachments": [{"type": "photo", "photo": {"sizes": []}}]}]
    }
    assert await vk.quote() == ("quote", None)
    vk.http.close()


async def test_long_caption():
    msg = AsyncMock()
    vk = AsyncMock()
    text = "♂" * 5000
    vk.quote.return_value = (text, "url")
    await gachi_quote(msg, vk)
    msg.answer_photo.assert_awaited_once_with("url", caption=None)
    assert "".join(c.args[0] for c in msg.answer.await_args_list) == text
    assert all(len(part.encode("utf-16-le")) <= 8192 for part in chunks("😀" * 5000))


async def test_music(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "music_dir", str(tmp_path))
    (tmp_path / "other.txt").touch()
    msg = AsyncMock()
    await audio_cmd(msg)
    msg.answer_audio.assert_not_called()
    (tmp_path / "song.MP3").touch()
    await audio_cmd(msg)
    msg.answer_audio.assert_awaited_once()


async def test_video_omits_title_and_link_preview(monkeypatch):
    from handlers.media import flex_cmd, video_cmd

    msg = AsyncMock()
    vk = VkService()
    with vk.http:
        monkeypatch.setattr(
            vk, "items", AsyncMock(return_value=[{"id": 42, "owner_id": -2, "title": "Title"}])
        )
        await video_cmd(msg, vk)
        assert msg.answer.await_args.args == ("Держи, buddy: https://vk.com/video-2_42",)
        assert msg.answer.await_args.kwargs["link_preview_options"].is_disabled
        await flex_cmd(msg, vk)
        assert msg.answer.await_args.args == ("Держи, buddy: https://vk.com/video-2_42",)
        assert msg.answer.await_args.kwargs["link_preview_options"].is_disabled


async def test_quota_and_cache(monkeypatch):
    from vk_api.exceptions import VkApiError

    vk = VkService()
    now = 1
    monkeypatch.setattr("services.vk_service.monotonic", lambda: now)
    error = VkApiError("secret")
    error.code = 2222
    method = Mock(side_effect=[{"items": [{"text": "quote"}]}, error, {"items": []}])
    monkeypatch.setattr(vk.api, "method", method)
    with vk.http:
        assert await vk.quote() == await vk.quote() == ("quote", None)
        assert method.call_count == 1
        now += 901
        assert await vk.quote() == ("quote", None)
        assert "Лимит" in await vk.video(vk.FLEX_GROUP)
        assert method.call_count == 2
        now += 301
        assert await vk.video(vk.VIDEO_GROUP) is None
        assert method.call_count == 3
