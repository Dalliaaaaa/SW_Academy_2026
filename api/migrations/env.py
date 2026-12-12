"""Alembic: models.py(Base.metadata)와 DB 를 비교해 변경 스크립트를 만들고 적용한다."""

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.db import DATABASE_URL, Base
import app.models  # noqa: F401  (테이블 등록)

config = context.config
url = config.get_main_option("sqlalchemy.url") or DATABASE_URL
target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config({"sqlalchemy.url": url}, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        # render_as_batch: SQLite 는 ALTER TABLE 이 약해서 표를 새로 만들어 옮기는 방식으로 바꾼다
        context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
