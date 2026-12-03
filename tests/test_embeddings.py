from datetime import date
from types import SimpleNamespace
from unittest.mock import ANY, MagicMock
from uuid import uuid4

import httpx
import psycopg
import pytest
from openai import APIConnectionError, RateLimitError

from backend.config import Settings, get_settings
from backend.services import rag


@pytest.fixture
def embedding_client(monkeypatch):
    client = MagicMock()
    factory = MagicMock(return_value=client)
    monkeypatch.setattr(rag, "OpenAI", factory)
    monkeypatch.setattr(rag, "get_settings", lambda: SimpleNamespace(
        openai_api_key="private-key", embedding_model="text-embedding-3-small",
    ))
    return factory, client.__enter__.return_value.embeddings.create


def test_defaults_and_empty_input(embedding_client, monkeypatch):
    factory, _ = embedding_client
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)
    assert Settings(_env_file=None).embedding_model == "text-embedding-3-small"
    assert rag.embed_texts([]) == []
    factory.assert_not_called()


def test_embeddings_restore_input_order_and_use_server_key(embedding_client):
    factory, create = embedding_client
    a, b = [0.1] * 1024, [0.2] * 1024
    create.return_value = SimpleNamespace(data=[
        SimpleNamespace(index=1, embedding=b), SimpleNamespace(index=0, embedding=a),
    ])
    assert rag.embed_texts(["a", "b"]) == [a, b]
    factory.assert_called_once_with(api_key="private-key", timeout=30, max_retries=2, http_client=ANY)
    create.assert_called_once_with(model="text-embedding-3-small", input=["a", "b"],
                                   dimensions=1024, encoding_format="float")


@pytest.mark.parametrize("items", [[], [(0, 1024), (0, 1024)], [(1, 1024)], [(0, 1536)]])
def test_embeddings_reject_invalid_response(embedding_client, items):
    _, create = embedding_client
    create.return_value = SimpleNamespace(data=[
        SimpleNamespace(index=index, embedding=[0.1] * size) for index, size in items
    ])
    with pytest.raises(ValueError, match="unexpected"):
        rag.embed_texts(["a"])


def test_missing_key_does_not_make_request(embedding_client, monkeypatch):
    factory, _ = embedding_client
    monkeypatch.setattr(rag, "get_settings", lambda: SimpleNamespace(openai_api_key=" "))
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        rag.embed_texts(["a"])
    factory.assert_not_called()


@pytest.mark.parametrize("kind", ["connection", "rate_limit"])
def test_api_failure_becomes_runtime_error_without_payload(embedding_client, kind, caplog):
    _, create = embedding_client
    request = httpx.Request("POST", "https://api.openai.com/v1/embeddings")
    create.side_effect = (APIConnectionError(request=request) if kind == "connection" else
                          RateLimitError("private-body", response=httpx.Response(429, request=request),
                                         body={"private-key": "private-input"}))
    with pytest.raises(RuntimeError, match="OpenAI embedding unavailable") as caught:
        rag.embed_texts(["private-input"])
    assert "private-" not in str(caught.value)
    assert "private-" not in caplog.text


@pytest.mark.parametrize("fails", [False, True])
def test_reembed_preserves_chunks_isolates_tenants_and_rolls_back(engine, monkeypatch, fails):
    settings = get_settings()
    model = settings.embedding_model
    tenant, other = f"EMBED_{uuid4().hex}", f"EMBED_{uuid4().hex}"
    old_vector = "[" + ",".join(["0.01"] * 1024) + "]"
    try:
        with psycopg.connect(settings.database_url) as conn:
            for org in (tenant, other):
                conn.execute("INSERT INTO tenants (id, name) VALUES (%s, %s)", (org, org))
                conn.execute("INSERT INTO projects (tenant_id, id, name) VALUES (%s, 'P', 'P')", (org,))
                for doc, status in (("D", "ready"), ("E", "error")):
                    conn.execute(
                        "INSERT INTO documents (tenant_id, project_id, id, title, version, "
                        "effective_from, effective_to, source_path, index_status) "
                        "VALUES (%s, 'P', %s, 'Title', '1', '2026-01-01', '2026-12-31', 'test.md', %s)",
                        (org, doc, status),
                    )
                    for index in range(17 if doc == "D" else 1):
                        conn.execute(
                            "INSERT INTO doc_chunks (tenant_id, project_id, document_id, chunk_index, "
                            "source_line, content, embedding_model, embedding) "
                            "VALUES (%s, 'P', %s, %s, %s, %s, 'old-model', %s::vector)",
                            (org, doc, index, index + 1, f"content-{index}", old_vector),
                        )
            before = conn.execute(
                "SELECT id, tenant_id, document_id, source_line, content FROM doc_chunks "
                "WHERE tenant_id IN (%s, %s) ORDER BY id", (tenant, other),
            ).fetchall()
        calls = []

        def embed(texts):
            calls.append(texts)
            if fails and len(calls) == 2:
                raise RuntimeError("offline")
            return [[0.2] * 1024 for _ in texts]

        monkeypatch.setattr(rag, "embed_texts", embed)
        if fails:
            with pytest.raises(RuntimeError, match="offline"):
                rag.reembed_documents(tenant)
        else:
            assert rag.reembed_documents(tenant) == 17
            assert rag.reembed_documents(tenant) == 0
        assert [len(batch) for batch in calls] == [16, 1]
        with psycopg.connect(settings.database_url) as conn:
            after = conn.execute(
                "SELECT id, tenant_id, document_id, source_line, content FROM doc_chunks "
                "WHERE tenant_id IN (%s, %s) ORDER BY id", (tenant, other),
            ).fetchall()
            assert after == before
            vectors = conn.execute(
                "SELECT tenant_id, document_id, embedding_model, embedding::text FROM doc_chunks "
                "WHERE tenant_id IN (%s, %s)", (tenant, other),
            ).fetchall()
            for org, doc, current_model, vector in vectors:
                changed = not fails and org == tenant and doc == "D"
                assert current_model == (model if changed else "old-model")
                assert vector == ("[" + ",".join(["0.2"] * 1024) + "]" if changed else old_vector)
        monkeypatch.setattr(rag, "embed_texts", lambda texts: calls.append(texts) or [[0.2] * 1024])
        hits = rag.search(tenant, "P", date(2026, 10, 7), "raw query", limit=100)
        assert len(hits) == (0 if fails else 17)
        assert calls[-1] == ["raw query"]
        assert rag.search(other, "P", date(2026, 10, 7), "raw query") == []
    finally:
        with psycopg.connect(settings.database_url) as conn:
            conn.execute("DELETE FROM doc_chunks WHERE tenant_id IN (%s, %s)", (tenant, other))
            conn.execute("DELETE FROM documents WHERE tenant_id IN (%s, %s)", (tenant, other))
            conn.execute("DELETE FROM projects WHERE tenant_id IN (%s, %s)", (tenant, other))
            conn.execute("DELETE FROM tenants WHERE id IN (%s, %s)", (tenant, other))
