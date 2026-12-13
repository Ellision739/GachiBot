import asyncio
import secrets
from time import monotonic

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

ENTRY = {"гачи управление", "/admin"}
EXIT = {"/stop", "/cancel", "гачи выход"}
TIMEOUT = 600


class Panel:
    """One private console for the configured owner. Never restore delivery after restart."""

    def __init__(self):
        self.started = monotonic()
        self.lock = asyncio.Lock()
        self.timer = None
        self.reset()

    def reset(self):
        if self.timer:
            self.timer.cancel()
            self.timer = None
        self.actions = {}
        self.mode = None
        self.chat_id = None
        self.expires = 0
        self.draft = None
        self.listen = "off"
        self.links = {}

    def touch(self):
        self.expires = monotonic() + TIMEOUT
        if self.timer:
            self.timer.cancel()
        self.timer = asyncio.get_running_loop().call_later(TIMEOUT, self._expire)

    def _expire(self):
        if self.lock.locked():
            self.timer = asyncio.get_running_loop().call_later(1, self._expire)
        elif self.expired():
            self.reset()
        else:
            self.timer = asyncio.get_running_loop().call_later(
                max(0, self.expires - monotonic()), self._expire
            )

    async def disconnect(self, cid):
        async with self.lock:
            if self.chat_id == cid:
                self.reset()

    def expired(self):
        return monotonic() >= self.expires

    def keyboard(self, rows):
        token = secrets.token_hex(6)
        self.actions = {}
        buttons = []
        for row in rows:
            line = []
            for label, *action in row:
                key = f"panel:{token}:{len(self.actions)}"
                self.actions[key] = tuple(action)
                line.append(InlineKeyboardButton(text=label, callback_data=key))
            buttons.append(line)
        self.touch()
        return InlineKeyboardMarkup(inline_keyboard=buttons)
