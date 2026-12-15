from unittest.mock import AsyncMock
from types import SimpleNamespace

from aiogram import Bot

from database.legacy import initialize
from database.repository import Repository
from main import create_dispatcher
from strings.ball import POOLS


async def test_dispatch(tmp_path, monkeypatch):
    from config import config

    monkeypatch.setattr(config, "data_dir", tmp_path)
    engine, sessions = await initialize(tmp_path)
    repo = Repository(sessions)
    dp = create_dispatcher(repo)
    bot = Bot("100:fake")
    api = bot.session.make_request = AsyncMock()
    api.return_value = SimpleNamespace(status="member")

    async def send(text, uid=2, reply=False, **fields):
        api.reset_mock()
        msg = dict(message_id=1, date=1, chat=dict(id=-1, type="supergroup"), text=text)
        msg["from"] = dict(id=uid, first_name="Test", is_bot=False)
        msg.update(fields)
        if reply:
            msg["reply_to_message"] = {**msg, "from": {**msg["from"], "id": 3}}
        await dp.feed_raw_update(bot, dict(update_id=1, message=msg))
        return [call.args[1] for call in api.await_args_list]

    try:

        async def private(uid, text="гачи управление"):
            api.reset_mock()
            msg = dict(message_id=7, date=1, chat=dict(id=uid, type="private"), text=text)
            msg["from"] = dict(id=uid, first_name="Owner", is_bot=False)
            await dp.feed_raw_update(bot, dict(update_id=2, message=msg))
            return [call.args[1] for call in api.await_args_list]

        async def click_button(view, label):
            key = next(
                b.callback_data
                for row in view.reply_markup.inline_keyboard
                for b in row
                if label in b.text
            )
            msg = dict(message_id=8, date=1700000000, chat=dict(id=1, type="private"), text="menu")
            msg["from"] = dict(id=100, first_name="Bot", is_bot=True)
            query = dict(id="query", chat_instance="test", data=key, message=msg)
            query["from"] = dict(id=1, first_name="Owner", is_bot=False)
            api.reset_mock()
            await dp.feed_raw_update(bot, dict(update_id=3, callback_query=query))
            return api.await_args_list[-1].args[1]

        assert not any(getattr(m, "reply_markup", None) for m in await private(20))
        menu = (await private(1))[-1]
        assert menu.reply_markup.inline_keyboard[0][0].text == "💬 Беседы"
        calls = await send("гачи кик", reply=True)
        assert not any(c.__api_method__ == "banChatMember" for c in calls)
        chats = await click_button(menu, "Беседы")
        group = await click_button(chats, "-1")
        group = await click_button(group, "Отключить триггеры")
        assert not await send("гачи привет")
        group = await click_button(group, "Включить триггеры")
        await click_button(group, "Живой диалог")
        sent = await private(1, "гачи помощь")
        assert len(sent) == 1 and sent[0].__api_method__ == "copyMessage" and sent[0].chat_id == -1
        await private(1, "/stop")
        assert not any(m.__api_method__ == "copyMessage" for m in await private(1, "hello"))
        for command in ["гачи помолчи", "гачи кик"]:
            response = (await private(20, command))[-1]
            assert "buddy" in response.text

        async def service(actor, target):
            api.reset_mock()
            msg = dict(
                message_id=5, date=1, chat=dict(id=-1, type="supergroup"), left_chat_member=target
            )
            msg["from"] = actor
            await dp.feed_raw_update(bot, dict(update_id=22, message=msg))
            return [call.args[1] for call in api.await_args_list]

        removed = dict(id=555, first_name="Member", is_bot=False)
        bot_user = dict(id=bot.id, first_name="Bot", is_bot=True)
        assert not await service(bot_user, removed)
        assert not await repo.user(bot.id)
        assert len(await service(removed, removed)) == 1
        help_text = (await send("гачи помощь"))[-1].text
        assert help_text.startswith("♂ Добро пожаловать в качалку, buddy! ♂\n\nОтветы от бота:")
        assert "гачи имя (имя)" in help_text and "гачи шар (вопрос)" in help_text
        assert "Для выбора" not in help_text
        assert help_text.count("(выделить участника)") == 2
        assert "гачи обнова" not in help_text and "Доступно всем" not in help_text
        assert "скобк" not in help_text and "Попробуй" not in help_text
        assert "\n\nДля администраторов" in help_text
        assert "Журнал обновлений" in (await send("гачи обнова"))[0].text
        assert help_text.index("гачи помолчи") < help_text.index("Для администраторов")
        calls = await send("гачи помолчи")
        assert [c.__api_method__ for c in calls] == ["sendMessage"]
        assert await repo.silent(-1)
        assert not await send("гачи помощь")
        await send("гачи помолчи")
        assert not await repo.silent(-1)
        api.return_value = SimpleNamespace(status="creator")
        calls = await send("гачи кик", reply=True)
        assert [c.__api_method__ for c in calls] == [
            "getChatMember",
            "banChatMember",
            "unbanChatMember",
            "sendMessage",
        ]
        await send("гачи помолчи")
        assert await repo.silent(-1)
        assert not await send("гачи помощь")
        await send("гачи помолчи")
        assert not await repo.silent(-1)
        for question in ("гачи шар, куда", "Гачи шар, куда?", "гачи шар куда пойдём?"):
            assert (await send(question))[-1].text.split("\n")[-1] in POOLS["куда"]
        assert (await send("гачи шар, откуда?"))[-1].text.split("\n")[-1] in POOLS["откуда"]
        assert "других мужиков" in (await send("гачи шар, кто из нас?"))[-1].text
        await send(
            "Привет", **{"from": dict(id=19, first_name="Bob", username="Buddy", is_bot=False)}
        )
        assert "@Buddy" in (await send("гачи шар, кто из нас?"))[-1].text
        assert "id=19" in (await send("гачи секс @bUDDy"))[-1].text
        assert " в " in (await send("гачи шар когда?"))[-1].text
        assert (await send("sorry"))[-1].text.startswith("Sorry")
        assert (await send("fuck you"))[-1].text.startswith("Oh")
        assert (await send("гачи привeт или нет"))[-1].text.startswith("Приветствую")
        huge = "😀" * 1900
        assert (await send("гачи имя " + huge))[-1].text.endswith("…, buddy!")
        assert (await repo.user(2)).nickname == huge
        pair = (await send("гачи секс " + huge))[-1].text
        assert len(pair.encode("utf-16-le")) <= 8192
        long_name = " ".join(["buddy"] * 50)
        await send("гачи имя " + long_name)
        assert "50 слов" in (await send("гачи имя " + long_name + " ещё"))[-1].text
        assert (await repo.user(2)).nickname == long_name
        await send("гачи имя Вася или Петя")
        assert (await repo.user(2)).nickname == "Вася или Петя"
        await send("гачи имя <b>Тест</b>")
        assert (await repo.user(2)).nickname == "<b>Тест</b>"
        assert "&lt;b&gt;" in (await send("гачи секс", reply=True))[-1].text
        # Telegram may carry an external reply instead of a nested message.
        origin = {
            "type": "user",
            "date": 1,
            "sender_user": {"id": 45, "first_name": "Вадим", "is_bot": False},
        }
        external = await send("гачи секс", external_reply={"origin": origin})
        assert "id=45" in external[-1].text and "Вадим" in external[-1].text
        hidden = {"type": "hidden_user", "date": 1, "sender_user_name": "Вадим <B>"}
        anonymous = await send("гачи секс", external_reply={"origin": hidden})
        assert "<b>Вадим &lt;B&gt;</b>" in anonymous[-1].text
        assert "id=45" not in anonymous[-1].text
        assert "гачи секс (имя)" in (await send("гачи секс"))[-1].text
        # Redacted shape of the real supergroup update: thread but no reply metadata.
        api.return_value = SimpleNamespace(message_id=150)
        prompt = (await send("гачи секс", message_id=149, message_thread_id=23))[-1]
        assert prompt.reply_markup.force_reply and prompt.reply_markup.selective
        prompt_message = dict(
            message_id=150, date=1, chat=dict(id=-1, type="supergroup"), text=prompt.text
        )
        prompt_message["from"] = bot_user
        assert not await send("Гость", uid=20, reply_to_message=prompt_message)
        assert not await send("Вадим")
        assert "качалку" in (await send("гачи помощь", reply_to_message=prompt_message))[-1].text
        result = (await send("Вадим", reply_to_message=prompt_message))[-1]
        assert "<b>Вадим</b>" in result.text and result.text.count("tg://user") == 1
        assert not await send("Вадим", reply_to_message=prompt_message)
        with monkeypatch.context() as clock:
            clock.setattr("handlers.gachi.monotonic", lambda: 10)
            await send("гачи секс", message_thread_id=23)
            clock.setattr("handlers.gachi.monotonic", lambda: 131)
            assert not await send("Вадим", reply_to_message=prompt_message)
        typed = (await send("гачи секс Вадим <B>", message_thread_id=23))[-1]
        assert "<b>Вадим &lt;B&gt;</b>" in typed.text
        forum = (await send("гачи секс", is_topic_message=True, message_thread_id=23))[-1]
        assert "гачи секс (имя)" in forum.text
        api.return_value = SimpleNamespace(status="creator")
        await send("Привет", **{"from": origin["sender_user"]})
        assert "id=45" in (await send("гачи секс вАдИм"))[-1].text
        await send("Привет", **{"from": dict(origin["sender_user"], id=46)})
        assert "несколько таких boy next door" in (await send("гачи секс Вадим"))[-1].text
        report = await send("гачи баг проверка")
        assert report[0].chat_id == config.admin_id and "проверка" in report[0].text
        assert report[-1].chat_id == -1
        await send("гачи банан", uid=1, reply=True)
        assert not await repo.user(3)
        await send("гачи бан", uid=1, reply=True)
        assert (await repo.user(3)).is_slave
        for silent in (False, True):
            assert await repo.silent(-1) == silent
            denied = await send("гачи помолчи", uid=3)
            assert "не имеет права голоса" in denied[-1].text
            assert await repo.silent(-1) == silent
            await send("гачи помолчи", uid=2)
        await send("гачи имя Вася", uid=3)
        assert (await repo.user(3)).is_slave
    finally:
        await bot.session.close()
        await engine.dispose()
