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


def apply_penalty(user: User):
    minutes = STAGES[min(user.punishment_count, len(STAGES) - 1)]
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
