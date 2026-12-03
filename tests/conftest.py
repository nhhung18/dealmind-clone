from pathlib import Path
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from alembic.config import Config
from alembic.script import ScriptDirectory
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db.base import sqlalchemy_url
from backend.main import app

ROOT = Path(__file__).resolve().parents[1]


@pytest_asyncio.fixture
async def client():
    """Async HTTP client for testing API endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def mock_llm():
    """Mock LLM to avoid calling OpenAI during tests.

    Usage in test:
        def test_something(mock_llm):
            # LLM calls will return mock response instead of hitting OpenAI
            ...
    """
    mock = AsyncMock()
    mock.ainvoke.return_value = AsyncMock(content="Mocked LLM response")
    return mock


@pytest.fixture(scope="session")
def engine():
    """Database đã ở revision head của Alembic; không có Postgres hoặc chưa migrate thì skip.

    Timeout ngắn để không treo khi DATABASE_URL trỏ tới máy không có Postgres.
    """
    head = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini"))).get_current_head()
    engine = create_engine(sqlalchemy_url(get_settings().database_url), connect_args={"connect_timeout": 3})
    try:
        with engine.connect() as connection:
            current = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception as exc:  # noqa: BLE001 — môi trường không có database / chưa migrate lần nào
        pytest.skip(f"Không dùng được database: {type(exc).__name__}")
    if current != head:
        pytest.skip(f"Database ở revision {current}, cần `alembic upgrade head` ({head})")
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    """Session trong một transaction bị rollback cuối test — commit trong code chỉ nhả savepoint."""
    connection = engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    outer.rollback()
    connection.close()


class MemoryStorage:
    """Kho object giả trong bộ nhớ thay MinIO cho test API; test MinIO thật ở test_services/test_storage.py."""

    def __init__(self):
        self.objects: dict[str, tuple[bytes, str]] = {}

    def ensure_ready(self) -> None:
        pass

    def put(self, key: str, data: bytes, content_type: str) -> None:
        from backend.services.storage import _check

        self.objects[_check(key)] = (data, content_type)

    def get(self, key: str) -> bytes:
        from backend.services.storage import ObjectNotFoundError

        if key not in self.objects:
            raise ObjectNotFoundError(key)
        return self.objects[key][0]

    def delete(self, key: str) -> None:
        self.objects.pop(key, None)

    def prune(self, prefix: str, older_than) -> int:
        return 0


@pytest.fixture
def memory_storage(monkeypatch):
    from backend.services import storage

    store = MemoryStorage()
    monkeypatch.setattr(storage, "get_storage", lambda: store)
    return store
