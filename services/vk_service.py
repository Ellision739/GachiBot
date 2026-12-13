import asyncio
import logging
import random

import requests
import vk_api
from vk_api.exceptions import VkApiError

from config import config

logger = logging.getLogger(__name__)


class TimedSession(requests.Session):
    def request(self, *args, **kwargs):
        kwargs.setdefault("timeout", (5, 15))
        return super().request(*args, **kwargs)


class VkService:
    VIDEO_GROUP = -150683496
    QUOTE_GROUP = -113661329
    FLEX_GROUP = -165104294

    def __init__(self):
        self.http = TimedSession()
        self.api = vk_api.VkApi(token=config.vk_user_token.get_secret_value(), session=self.http)
        self.lock = asyncio.Lock()

    async def items(self, method, owner):
        try:
            async with self.lock:
                result = await asyncio.to_thread(
                    self.api.method, method, {"owner_id": owner, "count": config.vk_post_count}
                )
        except (VkApiError, requests.RequestException, ValueError) as exc:
            logger.warning("VK %s: %s", method, type(exc).__name__)
            return None
        items = result.get("items") if isinstance(result, dict) else None
        return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []

    async def quote(self):
        posts = await self.items("wall.get", self.QUOTE_GROUP)
        if posts is None:
            return "ВК временно недоступен, buddy.", None
        random.shuffle(posts)
        fallback = None
        for post in posts:
            text = post.get("text") or ""
            fallback = fallback or text
            for att in post.get("attachments") or []:
                if not isinstance(att, dict) or att.get("type") != "photo":
                    continue
                sizes = (att.get("photo") or {}).get("sizes") or []
                for size in reversed(sizes):
                    if isinstance(size, dict) and size.get("url"):
                        return text, size["url"]
        return fallback or "Стену облизали, постов нет", None

    async def video(self, owner):
        videos = await self.items("video.get", owner)
        if videos is None:
            return "ВК временно недоступен, buddy."
        valid = [v for v in videos if "id" in v and "owner_id" in v]
        if not valid:
            return None
        video = random.choice(valid)
        url = f"https://vk.com/video{video['owner_id']}_{video['id']}"
        if owner == self.VIDEO_GROUP:
            return f"Держи, buddy: {url}"
        return f"Держи, buddy: {video.get('title', 'Gachi Video')}\n{url}"
