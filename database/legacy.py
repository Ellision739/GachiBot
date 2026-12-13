"""One-time transactional import. Never write to the legacy files."""

import asyncio
import json
from pathlib import Path

from pydantic import BaseModel, NaiveDatetime, NonNegativeInt
from sqlalchemy import func, select, text

from database.models import BannedWord, Chat, ImportRecord, User
from database.session import open_database, upgrade


class Stats(BaseModel):
    count: NonNegativeInt
    mute_until: NaiveDatetime | None


class Legacy(BaseModel):
    custom_usernames: dict[int, str]
    seen_ids: set[int]
    slave_stats: dict[int, Stats]
    silent_chats: set[int]
    ban_words: list[str]


def read_legacy(folder: Path):
    defaults = dict(
        custom_usernames={},
        seen_ids=[],
        slave_stats={},
        silent_chats=[],
        ban_words=["шаман", "шамов", "данил", "даниил"],
    )
    for key in defaults:
        path = folder / f"{key}.json"
        if path.exists():
            defaults[key] = json.loads(path.read_bytes())
        elif path.with_suffix(".json.bak").exists():
            raise FileNotFoundError(f"Восстанови {path} из резервной копии перед импортом")
    return Legacy.model_validate(defaults)


async def import_once(sessions, directory):
    async with sessions.begin() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        if await session.get(ImportRecord, "json"):
            return False
        legacy = await asyncio.to_thread(read_legacy, Path(directory))
        ids = legacy.seen_ids | legacy.custom_usernames.keys() | legacy.slave_stats.keys()
        for uid in ids:
            nickname = legacy.custom_usernames.get(uid)
            stats = legacy.slave_stats.get(uid)
            session.add(
                User(
                    id=uid,
                    nickname=nickname,
                    seen=uid in legacy.seen_ids,
                    is_slave=nickname == "fucking slave",
                    punishment_count=stats.count if stats else 0,
                    muted_until=stats.mute_until if stats else None,
                )
            )
        words = set(legacy.ban_words)
        session.add_all(Chat(id=cid, is_silent=True) for cid in legacy.silent_chats)
        session.add_all(BannedWord(word=word) for word in words)
        await session.flush()
        for table, records in [(User, ids), (Chat, legacy.silent_chats), (BannedWord, words)]:
            if await session.scalar(select(func.count()).select_from(table)) != len(records):
                raise ValueError(f"Несовпадение числа записей в {table.__tablename__}")
        session.add(ImportRecord(source="json"))
        return True


async def initialize(directory):
    await asyncio.to_thread(upgrade, directory)
    engine, sessions = open_database(directory)
    try:
        await import_once(sessions, directory)
    except BaseException:
        await engine.dispose()
        raise
    return engine, sessions


if __name__ == "__main__":
    from config import config

    async def run():
        engine, _ = await initialize(config.data_dir)
        await engine.dispose()

    asyncio.run(run())
