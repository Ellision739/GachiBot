from time import monotonic

from aiogram import Router, F
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery
from sqlalchemy import select

from config import config
from handlers import dialog
from database.models import Chat, Report
from services.panel import ENTRY, EXIT
from utils.text_utils import chunks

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
        chats, users, reports = await repo.counts()
        minutes = int((monotonic() - panel.started) // 60)
        text = (
            f"Управление GachiBot\n\nБесед — {chats} · Пользователей — {users}\n"
            f"Отчётов — {reports} · Время работы — {minutes // 60} ч {minutes % 60} мин"
        )
        rows = [
            [CHATS],
            [("🐞 Отчёты", "reports", 0)],
            [("↻ Обновить", "home"), ("Закрыть", "close")],
        ]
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
    elif section == "reports":
        page = args[0]
        reports, more = await repo.page(select(Report).order_by(Report.id.desc()), page)
        text = "Отчёты об ошибках" if reports else "Отчётов пока нет."
        rows = listing(
            [(f"#{r.id} · {r.body[:32]}", "report", r.id, page) for r in reports],
            more,
            section,
            page,
        )
    elif section == "report":
        report = await repo.lookup(Report, args[0])
        for part in chunks(report.body):
            await message.answer(part)
        text = f"Отчёт #{report.id} · Автор {report.author_id}\n{report.created_at} UTC"
        rows = [[("← Отчёты", "reports", args[1]), HOME]]
        edit = False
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
        text = f"{chat.title or 'Группа'} · {cid}\n\nУправление автоматическими ответами"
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
        elif command in EXIT:
            panel.reset()
            await message.answer("Управление завершено.")
        elif panel.mode:
            if panel.expired():
                panel.reset()
                await message.answer("Сеанс завершён. Сообщение не отправлено. /admin")
            else:
                try:
                    await dialog.input_message(message, panel, repo)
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
            if action[0] == "publish":
                return await dialog.publish(message, panel, repo)
            if action[0] == "feed":
                return await dialog.set_feed(message, panel, repo, action[1])
            await screen(message, panel, repo, action)
        except TelegramAPIError:
            panel.reset()
            await message.answer("Не удалось обновить панель. Откройте /admin.")
