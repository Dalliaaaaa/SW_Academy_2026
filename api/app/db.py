"""Database engine and session. SQLite for development; set DATABASE_URL for PostgreSQL in production:

    DATABASE_URL=postgresql+psycopg://user:pass@host:5432/supplement   (pip install "psycopg[binary]")
"""

import os
from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import API_DIR

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{API_DIR / 'data' / 'service.db'}")


class Base(DeclarativeBase):
    pass


def make_engine(url: str = DATABASE_URL):
    engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _fk(dbapi_conn, _):               # SQLite needs this for ON DELETE CASCADE
            dbapi_conn.execute("PRAGMA foreign_keys=ON")
    return engine


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db(url: str | None = None):
    """DB 를 최신 구조로 올린다 (alembic upgrade head). 서버가 켜질 때마다 불러도 된다: 이미 최신이면 아무것도 안 한다.

    예전에 create_all 로 만든 DB(alembic_version 표가 없는 DB)는 첫 버전(0001)으로 표시한 뒤 올린다.
    """
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    from . import models  # noqa: F401

    url = url or DATABASE_URL
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    eng = engine if url == DATABASE_URL else make_engine(url)
    tables = set(inspect(eng).get_table_names())
    if "users" in tables and "alembic_version" not in tables:
        command.stamp(cfg, "head")   # 예전 create_all 로 만든 DB = 지금 모델 그대로
    command.upgrade(cfg, "head")


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
