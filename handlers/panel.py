from time import monotonic

from aiogram import Router, F
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery
from sqlalchemy import select

from config import config
from handlers import dialog
from database.models import Chat, User, BannedWord
from services.users import SLAVE, Users, mute_time, penalty_minutes
from services.panel import ENTRY, EXIT

router = Router()
HOME = ("🏠 Меню", "home")
CHATS = ("💬 Беседы", "chats", 0)


def listing(items, more, section, page):
    rows = [[item] for item in items]
    nav = []
    if page:
        nav.append(("←", section, page - 1))
    if more:
        nav.append(("→", section, page + 1))
    if nav:
        rows.append(nav)
    rows.append([HOME])
    return rows


async def render(message, panel, text, rows, edit=False):
    markup = panel.keyboard(rows)
    if edit:
        await message.edit_text(text, reply_markup=markup)
    else:
        await message.answer(text, reply_markup=markup)


async def screen(message, panel, repo, action, edit=True):
    section, *args = action
    panel.reset()
    if section == "close":
        return await message.edit_text("Панель закрыта. Для входа напишите /admin.")
    if section == "home":
        chats, users = await repo.counts()
        minutes = int((monotonic() - panel.started) // 60)
        text = (
            f"Управление GachiBot\n\nБесед — {chats} · Пользователей — {users}\n"
            f"Время работы — {minutes // 60} ч {minutes % 60} мин"
        )
        rows = [
            [CHATS],
            [("👥 Пользователи", "users", 0), ("Кто в статусе slave", "restricted", 0)],
            [("Список запрещённых имён", "words", 0)],
            [("↻ Обновить", "home"), ("Закрыть", "close")],
        ]
    elif section in {"users", "restricted"}:
        page = args[0]
        query = select(User).order_by(User.id)
        if section == "restricted":
            query = query.where(User.is_slave)
        people, more = await repo.page(query, page)
        text = "Выберите пользователя" if people else "Список пуст."
        if section == "restricted":
            text = (
                "Пользователи со статусом slave, включая тех, у кого таймер уже истёк."
                if people
                else "Сейчас ни у кого нет статуса slave."
            )
        rows = listing(
            [
                (f"{(u.nickname or 'Без имени')[:30]} · {u.id}", "user", u.id, section, page)
                for u in people
            ],
            more,
            section,
            page,
        )
    elif section in {"user", "punish", "release", "apply", "clear"}:
        uid, origin, page = args
        users = Users(repo)
        if section == "apply":
            await users.punish(uid)
        elif section == "clear":
            await users.release(uid)
        user = await repo.user(uid)
        until = mute_time(user)
        minutes = penalty_minutes(user)
        text = (
            f"Имя: {(user.nickname or 'не задано')[:128]} · ID {uid}\n"
            f"Статус: {'slave' if user.is_slave else 'обычный'}\n"
            f"Наказаний за всё время: {user.punishment_count}\n"
        )
        if until:
            text += f"Смена имени и баг-репорты закрыты до {until}.\n"
        else:
            text += "Таймера нет. Смена имени и баг-репорты доступны.\n"
        if user.is_slave:
            text += (
                "Со статусом slave нельзя переключать режим тишины и начинать гачи секс. "
                "Разрешённое имя снимает статус, когда нет таймера."
            )
        if section in {"punish", "release"}:
            if section == "punish":
                text += (
                    f"\n\nВо всех чатах установить статус slave и имя «{SLAVE}»? "
                    f"Смена имени и баг-репорты заблокируются на {minutes} мин. с этого момента."
                )
                if user.nickname and user.nickname != SLAVE:
                    text += f" Имя «{user.nickname[:128]}» попадёт в список запрещённых."
                operation = "apply"
            else:
                text += "\n\nСнять статус и таймер? История наказаний и список запрещённых имён сохранятся."
                operation = "clear"
            rows = [[("Подтвердить", operation, *args), ("Отмена", "user", *args)]]
        else:
            rows = [[(f"Наказать: slave + таймер на {minutes} мин.", "punish", *args)]]
            if user.is_slave:
                label = "Снять статус и таймер" if until else "Снять статус slave"
                rows.append([(label, "release", *args)])
            rows.append([("← Назад", origin, page), HOME])
    elif section in {"words", "delete_word"}:
        page = args[0]
        if section == "delete_word":
            await Users(repo).remove_word(args[1])
        words, more = await repo.page(select(BannedWord.word).order_by(BannedWord.word), page)
        if not words and page:
            return await screen(message, panel, repo, ("words", page - 1), edit)
        text = "Запрещённые имена и части имён. Нажмите на запись, чтобы удалить её."
        rows = listing([(w[:45], "word", page, w) for w in words], more, "words", page)
        rows.insert(0, [("＋ Добавить имя", "add_word")])
    elif section == "word":
        text = f"Удалить из списка «{args[1][:256]}»?"
        rows = [[("Удалить", "delete_word", *args), ("Отмена", "words", args[0])]]
    elif section == "add_word":
        panel.mode = "word"
        text = "Введите имя или часть имени для запрета во всех чатах. Выход — /stop."
        rows = [[("Отмена", "words", 0)]]
    elif section == "chats":
        page = args[0]
        chats, more = await repo.page(
            select(Chat).where(Chat.active).order_by(Chat.title, Chat.id), page
        )
        text = "Выберите беседу" if chats else "Пока нет бесед. Отправьте команду боту в группе."
        rows = listing(
            [(f"{(c.title or 'Группа')[:32]} · {c.id}", "chat", c.id) for c in chats],
            more,
            section,
            page,
        )
    else:
        cid = args[0]
        chat = await repo.lookup(Chat, cid)
        if not chat or not chat.active:
            return await render(message, panel, "Беседа недоступна.", [[CHATS]], edit)
        if section in {"live", "draft"}:
            return await dialog.begin(message, panel, chat, section)
        if section == "silent":
            await repo.toggle(cid)
        elif section == "triggers":
            await repo.toggle_triggers(cid)
        chat = await repo.lookup(Chat, cid)
        title = "✓ Сообщение отправлено" if section == "sent" else "Управление беседой"
        text = f"{chat.title or 'Группа'} · {cid}\n\n{title}"
        rows = [
            [("✉ Разовая отправка", "draft", cid), ("🟢 Живой диалог", "live", cid)],
            [("🔔 Включить ответы" if chat.is_silent else "🔕 Включить тишину", "silent", cid)],
            [("Отключить триггеры" if chat.triggers else "Включить триггеры", "triggers", cid)],
            [CHATS, HOME],
        ]
    await render(message, panel, text, rows, edit)


async def private_message(message, panel, repo):
    command = (message.text or "").strip().lower()
    async with panel.lock:
        if command in ENTRY:
            await screen(message, panel, repo, ("home",), False)
        elif command == "/cancel" and panel.mode == "draft" and not panel.expired():
            await screen(message, panel, repo, ("chat", panel.chat_id), False)
        elif command in EXIT:
            panel.reset()
            await message.answer("Управление завершено.")
        elif panel.mode:
            if panel.expired():
                panel.reset()
                await message.answer("Сеанс завершён. Сообщение не отправлено. /admin")
            elif panel.mode == "word":
                try:
                    added = await Users(repo).add_word(message.text or "")
                except ValueError as exc:
                    await message.answer(str(exc))
                else:
                    panel.reset()
                    await message.answer("Имя добавлено." if added else "Уже в списке.")
                    await screen(message, panel, repo, ("words", 0), False)
            else:
                try:
                    sent_to = await dialog.input_message(message, panel, repo)
                    if sent_to is not None:
                        await screen(message, panel, repo, ("sent", sent_to), False)
                except TelegramAPIError:
                    panel.reset()
                    await message.answer(
                        "Ошибка Telegram. Проверьте доставку. Сеанс закрыт. /admin"
                    )
        else:
            return False
    return True


@router.callback_query(F.data.startswith("panel:"))
async def click(query: CallbackQuery, panel, repo):
    message = query.message
    if (
        query.from_user.id != config.admin_id
        or not message
        or message.chat.type != "private"
        or message.chat.id != config.admin_id
    ):
        return await query.answer("Нет доступа", show_alert=True)
    async with panel.lock:
        action = panel.actions.get(query.data)
        if not action or panel.expired():
            return await query.answer("Кнопка устарела. Откройте /admin", show_alert=True)
        await query.answer()
        try:
            if action[0] == "feed":
                return await dialog.set_feed(message, panel, repo, action[1])
            await screen(message, panel, repo, action)
        except TelegramAPIError:
            panel.reset()
            await message.answer("Не удалось обновить панель. Откройте /admin.")
