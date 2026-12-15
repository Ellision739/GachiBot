from contextlib import asynccontextmanager

from sqlalchemy import text, select, func
from sqlalchemy.ext.asyncio import async_sessionmaker

from database.models import Chat, User, Participant


class Repository:
    def __init__(self, sessions: async_sessionmaker):
        self.sessions = sessions

    @asynccontextmanager
    async def write(self):
        # Serialize read-modify-write across concurrent Telegram updates.
        async with self.sessions.begin() as session:
            await session.execute(text("BEGIN IMMEDIATE"))
            yield session

    async def user(self, uid: int):
        async with self.sessions() as session:
            return await session.get(User, uid)

    @staticmethod
    async def get_or_create(session, uid):
        user = await session.get(User, uid)
        if user is None:
            user = User(id=uid, punishment_count=0)
            session.add(user)
        return user

    async def mark_seen(self, uid: int):
        async with self.write() as session:
            user = await self.get_or_create(session, uid)
            if user.seen:
                return False
            user.seen = True
            return True

    async def silent(self, cid: int):
        async with self.sessions() as session:
            chat = await session.get(Chat, cid)
            return bool(chat and chat.is_silent)

    async def toggle(self, cid: int):
        async with self.write() as session:
            chat = await session.get(Chat, cid)
            if chat is None:
                chat = Chat(id=cid, is_silent=False)
                session.add(chat)
            chat.is_silent = not chat.is_silent
            return chat.is_silent

    async def lookup(self, model, key):
        async with self.sessions() as session:
            return await session.get(model, key)

    async def observe_chat(self, cid, title, active=True):
        chat = await self.lookup(Chat, cid)
        if chat and chat.title == title and chat.active == active:
            return chat
        async with self.write() as session:
            chat = await session.get(Chat, cid)
            if chat is None:
                chat = Chat(id=cid, is_silent=False)
                session.add(chat)
            chat.title, chat.active = title, active
            return chat

    async def toggle_triggers(self, cid):
        async with self.write() as session:
            chat = await session.get(Chat, cid)
            chat.triggers = not chat.triggers

    async def page(self, query, page, size=6):
        async with self.sessions() as session:
            rows = (await session.scalars(query.offset(page * size).limit(size + 1))).all()
            return rows[:size], len(rows) > size

    async def counts(self):
        async with self.sessions() as session:
            return (
                await session.execute(
                    select(
                        select(func.count()).select_from(Chat).where(Chat.active).scalar_subquery(),
                        select(func.count()).select_from(User).scalar_subquery(),
                    )
                )
            ).one()

    async def participants_by_name(self, cid, name):
        """Return matching participants from this group, including namesakes."""
        query = (
            select(Participant.user_id, Participant.first_name, User.nickname, Participant.username)
            .outerjoin(User, User.id == Participant.user_id)
            .where(Participant.chat_id == cid)
        )
        async with self.sessions() as session:
            rows = await session.execute(query)
            key = name.casefold()
            if key.startswith("@"):
                return [
                    (uid, first)
                    for uid, first, _, handle in rows
                    if handle and handle.casefold() == key[1:]
                ]
            matches = [
                (uid, first)
                for uid, first, nick, _ in rows
                if key == first.casefold() or (nick and key == nick.casefold())
            ]
        return matches
