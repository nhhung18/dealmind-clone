from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from backend import main
from backend.services import rag


@pytest.mark.asyncio
async def test_startup_does_not_call_embedding_api(monkeypatch, memory_storage):
    from backend.services import project_documents

    settings = SimpleNamespace(log_level="INFO", app_name="test", app_env="test")
    client = MagicMock()
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "build_turn_pipeline", lambda settings: object())
    monkeypatch.setattr(project_documents, "recover_interrupted", lambda: None)
    monkeypatch.setattr(rag, "OpenAI", client)
    app = SimpleNamespace(state=SimpleNamespace())
    async with main.lifespan(app):
        assert app.state.turn_pipeline is not None
    client.assert_not_called()
