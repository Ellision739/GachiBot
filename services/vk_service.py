import asyncio
import logging
import random
from time import monotonic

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

        self.cache = {}
        self.retry_after = 0.0

    async def items(self, method, owner):
        key = (method, owner)
        async with self.lock:
            now = monotonic()
            expires, cached = self.cache.get(key, (0, None))
            if now < expires or now < self.retry_after:
                return cached
            try:
                result = await asyncio.to_thread(
                    self.api.method, method, {"owner_id": owner, "count": config.vk_post_count}
                )
            except (VkApiError, requests.RequestException, ValueError) as exc:
                code = getattr(exc, "code", None)
                logger.warning("VK %s: %s, code=%s", method, type(exc).__name__, code)
                if code == 2222:
                    self.retry_after = monotonic() + 300
                    return cached
                return None
            items = result.get("items") if isinstance(result, dict) else None
            if not isinstance(items, list):
                return None
            records = [item for item in items if isinstance(item, dict)]
            self.cache[key] = (monotonic() + 900, records)
            return records

    def unavailable(self):
        if monotonic() < self.retry_after:
            return "ВК выдохся, buddy. Лимит запросов исчерпан, дай ему отдышаться."
        return "ВК временно недоступен, buddy."

    async def quote(self):
        posts = await self.items("wall.get", self.QUOTE_GROUP)
        if posts is None:
            return self.unavailable(), None
        posts = posts.copy()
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
            return self.unavailable()
        valid = [v for v in videos if "id" in v and "owner_id" in v]
        if not valid:
            return None
        video = random.choice(valid)
        url = f"https://vk.com/video{video['owner_id']}_{video['id']}"
        return f"Держи, buddy: {url}"
