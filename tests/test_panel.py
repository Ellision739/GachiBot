from itertools import count
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot
from aiogram.types import Message, CallbackQuery

from database.legacy import initialize
from database.repository import Repository
from handlers.panel import private_message, click
from handlers.dialog import relay
from services.panel import Panel


class Console:
    def __init__(self, repo):
        self.bot = Bot("100:fake")
        self.ids = count(1000)
        self.api = self.bot.session.make_request = AsyncMock(
            side_effect=lambda *a, **k: SimpleNamespace(message_id=next(self.ids))
        )
        self.panel = Panel()
        self.repo = repo

    def msg(self, text="Hello", cid=1, uid=1, **kw):
        raw = dict(
            message_id=next(self.ids),
            date=1,
            chat=dict(id=cid, type="private" if cid > 0 else "group", title="Team"),
            text=text,
            **kw,
        )
        raw["from"] = dict(id=uid, first_name="Person", is_bot=uid == 100)
        return Message.model_validate(raw, context={"bot": self.bot})

    async def send(self, text, **kw):
        await private_message(self.msg(text, **kw), self.panel, self.repo)

    def key(self, name):
        return next(key for key, action in self.panel.actions.items() if action[0] == name)

    async def press(self, name, uid=1, cid=1):
        key = name if name.startswith("panel:") else self.key(name)
        query = CallbackQuery(
            id="q",
            chat_instance="x",
            data=key,
            from_user=self.msg(uid=uid).from_user,
            message=self.msg(cid=cid, uid=100),
        ).as_(self.bot)
        await click(query, self.panel, self.repo)

    def copies(self):
        return [
            c.args[1] for c in self.api.await_args_list if c.args[1].__api_method__ == "copyMessage"
        ]


@pytest.fixture
async def console(tmp_path):
    engine, sessions = await initialize(tmp_path)
    repo = Repository(sessions)
    c = Console(repo)
    try:
        await repo.observe_chat(-7, "Team")
        await c.send("/admin")
        await c.press("chats")
        await c.press("chat")
        yield c
    finally:
        await c.bot.session.close()
        await engine.dispose()


async def test_single_send_and_stale_buttons(console):
    c = console
    await c.press("draft", uid=2)
    await c.press("draft", cid=-7)
    assert c.panel.mode is None
    await c.press("draft")
    cancel = c.key("chat")
    await c.send("Hello")
    assert [m.chat_id for m in c.copies()] == [-7]
    assert c.panel.mode is None and ("draft", -7) in c.panel.actions.values()
    assert "отправлено" in c.api.await_args.args[1].text
    await c.press(cancel)
    await c.send("Not for group")
    assert len(c.copies()) == 1


async def test_cancel_returns_to_same_chat(console):
    c = console
    for via_button in (True, False):
        await c.press("draft")
        await c.send("skip", has_protected_content=True)
        assert c.panel.mode == "draft"
        if via_button:
            await c.press("chat")
        else:
            await c.send("/cancel")
        assert not c.copies() and c.panel.mode is None
        assert ("live", -7) in c.panel.actions.values()


async def test_live_and_expiry(console):
    c = console
    await c.press("live")
    await c.send("hello")
    await c.send(
        None,
        sticker=dict(
            file_id="1",
            file_unique_id="1",
            type="regular",
            width=10,
            height=10,
            is_animated=False,
            is_video=False,
        ),
    )
    await c.send("skip", has_protected_content=True)
    await c.send("skip", reply_to_message=c.msg())
    assert [m.chat_id for m in c.copies()] == [-7, -7]
    c.panel.expires = 0
    await c.send("expired")
    assert len(c.copies()) == 2 and not c.panel.mode


async def test_reply_bridge_and_stop(console):
    c = console
    await c.press("live")
    incoming = c.msg(cid=-7, uid=3, reply_to_message=c.msg(cid=-7, uid=100))
    await relay(incoming, c.panel)
    assert not c.copies()
    await c.press("feed")
    await relay(c.msg(cid=-7, uid=3), c.panel)
    await relay(c.msg(cid=-8, uid=3), c.panel)
    assert not c.copies()
    await relay(incoming, c.panel)
    assert c.copies()[0].chat_id == 1
    reply = c.msg().model_copy(update={"message_id": list(c.panel.links)[-1]})
    await c.send("answer", reply_to_message=reply)
    assert c.copies()[-1].reply_parameters.message_id == incoming.message_id
    await c.send("/stop")
    await relay(incoming, c.panel)
    assert len(c.copies()) == 2


async def test_left_group(console):
    c = console
    await c.press("live")
    await c.repo.observe_chat(-7, "Team", False)
    await c.send("no")
    assert not c.copies() and not c.panel.mode


async def test_moderation_and_words(console):
    from services.users import Users
    from database.models import BannedWord

    c = console
    await Users(c.repo).rename(33, "Participant")
    await c.press("home")
    assert all(a[0] != "reports" for a in c.panel.actions.values())
    await c.press("users")
    await c.press("user")
    card = c.api.await_args.args[1]
    assert "Особый статус" not in card.text and "Таймера нет" in card.text
    assert "5 мин." in card.reply_markup.inline_keyboard[0][0].text
    await c.press("punish")
    assert not (await c.repo.user(33)).is_slave
    await c.press("apply")
    assert (await c.repo.user(33)).is_slave
    card = c.api.await_args.args[1]
    assert "Статус: slave" in card.text and "закрыты до" in card.text
    assert "10 мин." in card.reply_markup.inline_keyboard[0][0].text
    await c.press("release")
    await c.press("clear")
    user = await c.repo.user(33)
    assert not user.is_slave and not user.muted_until and user.punishment_count == 1
    await c.press("home")
    await c.press("words")
    await c.press("add_word")
    await c.send("AAA")
    assert await c.repo.lookup(BannedWord, "aaa")
    await c.press("word")
    await c.press("delete_word")
    assert not await c.repo.lookup(BannedWord, "aaa")


async def test_auto_close_clears_reply_targets(console, monkeypatch):
    import asyncio
    import services.panel

    monkeypatch.setattr(services.panel, "TIMEOUT", 0.01)
    await console.press("live")
    console.panel.links[1] = 2
    await asyncio.sleep(0.06)
    assert not console.panel.links and console.panel.mode is None
    assert not console.panel.actions


async def test_all_messages_opt_in_and_revoke(console):
    c = console
    await c.press("live")
    key = next(k for k, a in c.panel.actions.items() if a == ("feed", "all"))
    await c.press(key)
    assert not any(
        call.args[1].__api_method__ == "sendMessage" and call.args[1].chat_id == -7
        for call in c.api.await_args_list
    )
    await relay(c.msg(cid=-7, uid=4), c.panel)
    assert len(c.copies()) == 1
    await c.panel.disconnect(-7)
    await relay(c.msg(cid=-7, uid=4), c.panel)
    assert len(c.copies()) == 1 and not c.panel.mode
