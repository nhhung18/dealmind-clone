"""Alembic: model trong backend.db.models là nguồn sự thật; migration sinh bằng autogenerate."""

import warnings
from logging.config import fileConfig

from alembic import context
from sqlalchemy import exc as sa_exc

import backend.db.models  # noqa: F401 — nạp đủ bảng vào metadata
from backend.config import get_settings
from backend.db.base import Base, sqlalchemy_url

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Reflection chưa biết kiểu `vector` của pgvector → coi như NullType và bỏ qua khi so kiểu.
warnings.filterwarnings("ignore", message="Did not recognize type 'vector'", category=sa_exc.SAWarning)

target_metadata = Base.metadata
URL = sqlalchemy_url(get_settings().database_url)


def run_migrations_offline() -> None:
    context.configure(url=URL, target_metadata=target_metadata, literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    from sqlalchemy import create_engine, pool

    engine = create_engine(URL, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
