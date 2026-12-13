from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


def database_url(directory, driver="sqlite"):
    folder = Path(directory).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    return URL.create(driver, database=str(folder / "gachi.sqlite3"))


def upgrade(directory):
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    engine = create_engine(database_url(directory))
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, "head")
    finally:
        engine.dispose()


def open_database(directory):
    engine = create_async_engine(
        database_url(directory, "sqlite+aiosqlite"), connect_args={"timeout": 15}
    )
    return engine, async_sessionmaker(engine, expire_on_commit=False)
