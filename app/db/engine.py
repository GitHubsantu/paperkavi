import sqlite3
from typing import Any

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import URL, Engine, create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import ROOT, Settings


def migration_config() -> Config:
    return Config(str(ROOT / "alembic.ini"))


def connect(settings: Settings) -> Engine:
    settings.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    database = settings.data_dir / "paperkavi.sqlite3"
    if database.is_symlink() or database.resolve().parent != settings.data_dir:
        raise ValueError("Unsafe database location")
    engine = create_engine(
        URL.create("sqlite", database=str(database)),
        connect_args={"check_same_thread": False, "timeout": 5},
    )

    @event.listens_for(engine, "connect")
    def configure(conn: sqlite3.Connection, _: Any) -> None:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.isolation_level = None

    @event.listens_for(engine, "begin")
    def begin(connection: Any) -> None:
        connection.exec_driver_sql(
            "BEGIN IMMEDIATE" if connection.get_execution_options().get("write") else "BEGIN"
        )

    return engine


def current_schema() -> str | None:
    return ScriptDirectory.from_config(migration_config()).get_current_head()


def ready(engine: Engine, head: str | None) -> bool:
    try:
        with engine.connect() as conn:
            if not head or conn.scalar(text("SELECT version_num FROM alembic_version")) != head:
                return False
            conn.execute(text("SELECT id FROM shops LIMIT 1"))
            return True
    except SQLAlchemyError:
        return False
