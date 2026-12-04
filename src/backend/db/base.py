"""Nền cho model code-first: Base, quy ước đặt tên constraint, engine.

Schema do model quyết định; Alembic so model với database để sinh migration
(`alembic revision --autogenerate`). Xem docs/architecture/db-schema.md.
"""

from collections.abc import Iterator
from datetime import datetime
from functools import lru_cache

from sqlalchemy import DateTime, MetaData, Text, create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, mapped_column, sessionmaker

from backend.config import get_settings

# Trùng tên Postgres tự đặt, để các bảng RAG tạo bằng rag_schema.sql (không đặt
# tên constraint) khớp với model và autogenerate không đòi đổi tên.
NAMING_CONVENTION = {
    "pk": "%(table_name)s_pkey",
    "uq": "%(table_name)s_%(column_0_N_name)s_key",
    "fk": "%(table_name)s_%(column_0_N_name)s_fkey",
    "ck": "%(table_name)s_%(constraint_name)s_check",
    "ix": "%(table_name)s_%(column_0_N_name)s_idx",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    # str → text (không phải varchar) và mốc thời gian luôn có múi giờ.
    type_annotation_map = {str: Text(), datetime: DateTime(timezone=True)}


def uuid_pk():
    return mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))


def sqlalchemy_url(database_url: str) -> str:
    """DATABASE_URL dạng `postgresql://` (psycopg dùng trực tiếp) → driver psycopg 3 cho SQLAlchemy."""
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgresql://")
    return database_url


@lru_cache
def get_engine() -> Engine:
    return create_engine(sqlalchemy_url(get_settings().database_url), pool_pre_ping=True)


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Dependency FastAPI: một session mỗi request, tự đóng khi xong."""
    with get_sessionmaker()() as session:
        yield session
