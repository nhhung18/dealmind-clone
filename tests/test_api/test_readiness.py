from types import SimpleNamespace

import pytest

from backend.api import health
from backend.db.base import get_db
from backend.main import app


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["ready", "old_schema", "db_down", "storage_down", "storage_error"])
async def test_readiness_requires_current_schema_and_storage_without_exposing_errors(client, monkeypatch, state):
    monkeypatch.setattr(health.ScriptDirectory, "from_config", lambda _: SimpleNamespace(get_current_head=lambda: "head"))

    class Database:
        def scalar(self, _):
            if state == "db_down":
                raise RuntimeError("private database credentials")
            return "old" if state == "old_schema" else "head"

    def storage_ready():
        if state == "storage_error":
            raise RuntimeError("private storage credentials")
        return state != "storage_down"

    monkeypatch.setattr(health, "get_storage", lambda: SimpleNamespace(is_ready=storage_ready))
    app.dependency_overrides[get_db] = Database
    try:
        result = await client.get("/ready")
        assert result.status_code == (200 if state == "ready" else 503)
        assert result.json() == {"status": "ready" if state == "ready" else "not_ready"}
        assert result.headers["cache-control"] == "no-store"
    finally:
        app.dependency_overrides.clear()
