from datetime import datetime, timedelta

from sqlalchemy import select

from database.models import BannedWord, User
from database.repository import Repository

SLAVE = "fucking slave"
STAGES = (5, 10, 30, 60, 120, 300, 720, 1440)


def mute_time(user: User | None):
    if user and user.muted_until and user.muted_until > datetime.now():
        return user.muted_until.strftime("%H:%M %d.%m")
    return None


def penalty_minutes(user: User) -> int:
    return STAGES[min(user.punishment_count, len(STAGES) - 1)]


def apply_penalty(user: User):
    minutes = penalty_minutes(user)
    user.punishment_count += 1
    user.muted_until = datetime.now() + timedelta(minutes=minutes)
    user.nickname = SLAVE
    user.is_slave = True


class Users:
    def __init__(self, repo: Repository):
        self.repo = repo

    async def rename(self, uid: int, name: str):
        async with self.repo.write() as session:
            user = await self.repo.get_or_create(session, uid)
            if mute_time(user):
                return user
            words = await session.scalars(select(BannedWord.word))
            if any(word.casefold() in name.casefold() for word in words):
                apply_penalty(user)
                return user
            user.is_slave = False
            user.nickname = name
            user.muted_until = None
            return user

    async def punish(self, uid: int):
        async with self.repo.write() as session:
            user = await self.repo.get_or_create(session, uid)
            if user.nickname and user.nickname != SLAVE:
                word = user.nickname.casefold()
                if not await session.get(BannedWord, word):
                    session.add(BannedWord(word=word))
            apply_penalty(user)
            return user

    async def release(self, uid: int):
        async with self.repo.write() as session:
            user = await session.get(User, uid)
            if user and user.is_slave:
                user.is_slave = False
                user.muted_until = None
                if user.nickname == SLAVE:
                    user.nickname = None

    async def add_word(self, word: str):
        word = word.strip().casefold()
        if not word or len(word) > 128:
            raise ValueError("Введите от 1 до 128 символов.")
        async with self.repo.write() as session:
            words = await session.scalars(select(BannedWord.word))
            if any(w.casefold() == word for w in words):
                return False
            session.add(BannedWord(word=word))
            return True

    async def remove_word(self, word: str):
        async with self.repo.write() as session:
            record = await session.get(BannedWord, word)
            if record:
                await session.delete(record)
