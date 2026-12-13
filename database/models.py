from datetime import datetime

from sqlalchemy import BigInteger, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    nickname: Mapped[str | None]
    seen: Mapped[bool] = mapped_column(default=False)
    is_slave: Mapped[bool] = mapped_column(default=False)
    punishment_count: Mapped[int] = mapped_column(default=0)
    muted_until: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.current_timestamp())


class Chat(Base):
    __tablename__ = "chats"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    is_silent: Mapped[bool]


class BannedWord(Base):
    __tablename__ = "banned_words"
    word: Mapped[str] = mapped_column(primary_key=True)


class ImportRecord(Base):
    __tablename__ = "imports"
    source: Mapped[str] = mapped_column(primary_key=True)
