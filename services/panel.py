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
        self.reset()

    def reset(self):
        self.actions = {}
        self.mode = None
        self.chat_id = None
        self.expires = 0
        self.draft = None
        self.listen = "off"
        self.links = {}

    def touch(self):
        self.expires = monotonic() + TIMEOUT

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
