from unittest.mock import AsyncMock
from types import SimpleNamespace

from aiogram import Bot

from database.legacy import initialize
from database.repository import Repository
from main import create_dispatcher
from strings.phrases import SHAR_PHRASES


async def test_dispatch(tmp_path, monkeypatch):
    from config import config

    monkeypatch.setattr(config, "data_dir", tmp_path)
    engine, sessions = await initialize(tmp_path)
    repo = Repository(sessions)
    dp = create_dispatcher(repo)
    bot = Bot("1:fake")
    api = bot.session.make_request = AsyncMock()
    api.return_value = SimpleNamespace(status="member")

    async def send(text, uid=2, reply=False):
        api.reset_mock()
        msg = dict(message_id=1, date=1, chat=dict(id=-1, type="supergroup"), text=text)
        msg["from"] = dict(id=uid, first_name="Test", is_bot=False)
        if reply:
            msg["reply_to_message"] = {**msg, "from": {**msg["from"], "id": 3}}
        await dp.feed_raw_update(bot, dict(update_id=1, message=msg))
        return [call.args[1] for call in api.await_args_list]

    try:

        async def open_panel(uid):
            api.reset_mock()
            msg = dict(
                message_id=7, date=1, chat=dict(id=uid, type="private"), text="гачи управление"
            )
            msg["from"] = dict(id=uid, first_name="Owner", is_bot=False)
            await dp.feed_raw_update(bot, dict(update_id=2, message=msg))
            return [call.args[1] for call in api.await_args_list]

        assert not any(getattr(m, "reply_markup", None) for m in await open_panel(20))
        menu = (await open_panel(1))[-1]
        assert menu.reply_markup.inline_keyboard[0][0].text == "💬 Беседы"
        calls = await send("гачи кик", reply=True)
        assert not any(c.__api_method__ == "banChatMember" for c in calls)
        assert "Журнал обновлений" in (await send("гачи обнова"))[0].text
        await send("гачи помолчи")
        assert not await repo.silent(-1)
        api.return_value = SimpleNamespace(status="creator")
        await send("гачи помолчи")
        assert await repo.silent(-1)
        assert not await send("гачи помощь")
        await send("гачи помолчи")
        assert not await repo.silent(-1)
        for question in ("гачи шар, куда", "Гачи шар, куда?", "гачи шар куда пойдём?"):
            assert (await send(question))[-1].text in SHAR_PHRASES["куда"]
        assert (await send("гачи шар, откуда?"))[-1].text in SHAR_PHRASES["откуда"]
        assert " в " in (await send("гачи шар когда?"))[-1].text
        assert (await send("sorry"))[-1].text.startswith("Sorry")
        assert (await send("fuck you"))[-1].text.startswith("Oh")
        assert (await send("гачи привeт или нет"))[-1].text.startswith("Приветствую")
        await send("гачи имя Вася или Петя")
        assert (await repo.user(2)).nickname == "Вася или Петя"
        await send("гачи имя <b>Тест</b>")
        assert (await repo.user(2)).nickname == "<b>Тест</b>"
        assert "&lt;b&gt;" in (await send("гачи секс", reply=True))[-1].text
        await send("гачи банан", uid=1, reply=True)
        assert not await repo.user(3)
        await send("гачи бан", uid=1, reply=True)
        assert (await repo.user(3)).is_slave
        await send("гачи имя Вася", uid=3)
        assert (await repo.user(3)).is_slave
    finally:
        await bot.session.close()
        await engine.dispose()
