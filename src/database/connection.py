from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import Connection

from src.config import get_database_url

_ENGINE: Optional[Engine] = None

def build_engine(database_url: Optional[str] = None) -> Engine:
    url = database_url or get_database_url()
    is_sqlite = url.startswith("sqlite")

    if is_sqlite:
        engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()

        return engine

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_recycle=300,
        future=True,
    )

def get_engine() -> Engine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = build_engine()
    return _ENGINE

def set_engine(engine: Optional[Engine]) -> None:
    global _ENGINE
    _ENGINE = engine

@contextmanager
def get_connection(engine: Optional[Engine] = None) -> Iterator[Connection]:
    eng = engine or get_engine()
    with eng.begin() as conn:
        yield conn

def check_database_health(engine: Optional[Engine] = None) -> dict:
    eng = engine or get_engine()
    dialect = eng.dialect.name
    with eng.connect() as conn:
        conn.execute(text("SELECT 1"))
        if dialect == "postgresql":
            tables = conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
                )
            ).scalars().all()
        else:
            tables = conn.execute(
                text("SELECT name FROM sqlite_master WHERE type='table'")
            ).scalars().all()
    return {
        "ok": True,
        "dialect": dialect,
        "tables": sorted(tables),
        "schema_ready": "produtos" in tables and "lancamentos_financeiros" in tables,
    }
