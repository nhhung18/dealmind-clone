import json
from datetime import date
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from uuid import uuid4

import psycopg
import pytest

from backend.config import Settings, get_settings
from backend.services import fact_check, rag


def test_mock_evidence_survives_chunking():
    root = Path(__file__).resolve().parents[1] / "mock-documents"
    docs = {doc.document_id: doc for doc in (rag.parse_markdown(path) for path in root.glob("*.md"))}
    cases = json.loads((root / "fact_check_cases.json").read_text(encoding="utf-8"))
    assert len(docs) == 5 and len(cases) == 22
    for case in cases:
        if case["evidence_quote"]:
            doc = docs[case["expected_document_id"]]
            when = date.fromisoformat(case["session_date"])
            assert doc.effective_from <= when <= doc.effective_to
            assert any(case["evidence_quote"] in chunk.content for chunk in doc.chunks)


@pytest.mark.parametrize("provider", ["gemini", "openai"])
def test_fact_check_rejects_unknown_chunk(monkeypatch, provider):
    monkeypatch.setattr(fact_check, "get_settings", lambda: SimpleNamespace(llm_provider=provider, openai_api_key="test-key"))
    monkeypatch.setattr(fact_check, "search", lambda *args, **kwargs: [
        {"chunk_id": 7, "document_id": "DOC_A", "content": "Giá 8%", "source_line": 1,
         "version": "1.0", "effective_from": "2026-01-01", "effective_to": "2026-12-31"}
    ])
    monkeypatch.setattr(fact_check, f"{provider}_decide", lambda *args: fact_check.Decision(
        verdict="INCORRECT", chunk_id=8, explanation="Sai"
    ))
    result = fact_check.fact_check("TEST", "PROJECT", date(2026, 9, 15), "Giá 10%")
    assert result["verdict"] == "UNVERIFIABLE"
    assert result["document_id"] is None


@pytest.mark.parametrize("provider", ["gemini", "openai"])
def test_fact_check_cites_retrieved_content(monkeypatch, provider):
    monkeypatch.setattr(fact_check, "get_settings", lambda: SimpleNamespace(llm_provider=provider, openai_api_key="test-key"))
    content = "Giá bán đã bao gồm thuế VAT theo chính sách hiện hành."
    monkeypatch.setattr(fact_check, "search", lambda *args, **kwargs: [
        {"chunk_id": 7, "document_id": "DOC_A", "content": content,
         "source_path": "mock-documents/policy.md", "source_line": 12,
         "version": "1.0", "effective_from": "2026-01-01", "effective_to": "2026-12-31"}
    ])
    monkeypatch.setattr(fact_check, f"{provider}_decide", lambda *args: fact_check.Decision(
        verdict="CORRECT", chunk_id=7, explanation="Khớp tài liệu"
    ))
    result = fact_check.fact_check("TEST", "PROJECT", date(2026, 9, 15), "Giá đã gồm VAT")
    assert result["evidence_quote"] == content
    assert result["source_path"] == "mock-documents/policy.md"
    assert result["source_line"] == 12


@pytest.mark.parametrize("model", ["gpt-4o-mini", "gpt-4.1-mini", ""])
def test_openai_decide_requests_json_with_decision_schema(monkeypatch, model):
    import openai

    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({
            "verdict": "INCORRECT", "chunk_id": 7, "explanation": "Tài liệu ghi 8%.",
        })))])

    monkeypatch.setattr(fact_check, "get_settings", lambda: SimpleNamespace(
        openai_api_key="test-key", model_name=model,
    ))
    monkeypatch.setattr(openai, "OpenAI", lambda **kwargs: SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
    ))
    decision = fact_check.openai_decide("Chỉ kiểm chứng từ tài liệu.", '{"claim":"Giảm 50%"}')
    assert decision.verdict == "INCORRECT" and decision.chunk_id == 7
    assert captured["model"] == (model or "gpt-4.1-mini")
    assert captured["response_format"] == {"type": "json_object"}
    system = captured["messages"][0]["content"]
    assert "JSON" in system
    assert json.loads(system.split("schema: ", 1)[1]) == fact_check.Decision.model_json_schema()
    assert "test-key" not in system


@pytest.mark.parametrize("model,expected", [
    ("gpt-4.1-mini", {"temperature": 0.0}),
    ("gpt-5.6-luna", {"reasoning_effort": "none", "temperature": 0.0}),  # 5.6 nhận temperature chỉ khi effort=none
    ("gpt-5-mini", {"reasoning_effort": "minimal"}),                      # gpt-5 bản 5.0: minimal, không temperature
])
def test_openai_decide_sends_sampling_params_the_model_accepts(monkeypatch, model, expected):
    import openai

    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({
            "verdict": "CORRECT", "chunk_id": 1, "explanation": "Khớp tài liệu.",
        })))])

    monkeypatch.setattr(fact_check, "get_settings", lambda: SimpleNamespace(openai_api_key="test-key", model_name=model))
    monkeypatch.setattr(openai, "OpenAI", lambda **kwargs: SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
    ))
    fact_check.openai_decide("Chỉ kiểm chứng từ tài liệu.", '{"claim":"x"}')
    assert {k: captured[k] for k in ("temperature", "reasoning_effort") if k in captured} == expected
    assert captured["seed"] == 20260927 and captured["model"] == model


def test_gemini_decide_sends_schema_and_keeps_key_out_of_url(monkeypatch, caplog):
    caplog.set_level("INFO", logger="backend.services.fact_check")
    clock = iter([1.0, 8.0])
    monkeypatch.setattr(fact_check, "perf_counter", lambda: next(clock))
    captured = {}

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["calls"] = captured.get("calls", 0) + 1
        if captured["calls"] == 1:
            raise HTTPError(request.full_url, 503, "Service Unavailable", {}, BytesIO(b"{}"))
        if captured["calls"] == 2:
            body = json.dumps({"error": {"message": "Please retry in 0.5s"}}).encode()
            raise HTTPError(request.full_url, 429, "Too Many Requests", {}, BytesIO(body))
        if captured["calls"] == 3:
            raise TimeoutError("temporary timeout")
        return BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps({
            "verdict": "NOT_FOUND", "chunk_id": None, "explanation": "Không có chứng cứ",
        })}]}}]}).encode("utf-8"))

    monkeypatch.setattr(fact_check, "get_settings", lambda: SimpleNamespace(
        gemini_api_key="test-key", gemini_model="gemini-3.8-flash"
    ))
    monkeypatch.setattr(fact_check, "urlopen", fake_urlopen)
    monkeypatch.setattr(fact_check, "sleep", lambda seconds: captured.setdefault("delays", []).append(seconds))
    decision = fact_check.gemini_decide("rules", "claim")
    request = captured["request"]
    payload = json.loads(request.data)
    assert decision.verdict == "NOT_FOUND"
    assert captured["calls"] == 4
    assert captured["delays"] == [1, 1.5, 4]
    assert request.get_header("X-goog-api-key") == "test-key"
    assert "test-key" not in request.full_url
    assert payload["generationConfig"]["responseFormat"]["text"]["mimeType"] == "APPLICATION_JSON"
    assert payload["generationConfig"]["responseFormat"]["text"]["schema"]["properties"]["verdict"]["enum"]
    timing = [record.getMessage() for record in caplog.records if "stage=" in record.getMessage()]
    assert timing == ["stage=fact_check_llm elapsed_ms=7000.00 status=ok"]
    assert "test-key" not in caplog.text
    assert "claim" not in caplog.text


@pytest.mark.parametrize("fails", [False, True])
def test_embedding_timing_preserves_result_and_failure_without_payload(monkeypatch, caplog, fails):
    caplog.set_level("INFO", logger="backend.services.rag")
    vector = [0.0] * rag.EMBEDDING_DIMENSIONS

    def create(**kwargs):
        assert kwargs == {"model": "text-embedding-3-small", "input": ["private-claim-marker"],
                          "dimensions": 1024, "encoding_format": "float"}
        if fails:
            raise RuntimeError("private-error-marker")
        return SimpleNamespace(data=[SimpleNamespace(index=0, embedding=vector)])

    from unittest.mock import MagicMock

    client = MagicMock()
    client.__enter__.return_value.embeddings.create.side_effect = create
    monkeypatch.setattr(rag, "OpenAI", lambda **kwargs: client)
    monkeypatch.setattr(rag, "get_settings", lambda: SimpleNamespace(
        openai_api_key="private-key-marker", embedding_model="text-embedding-3-small",
    ))
    if fails:
        with pytest.raises(RuntimeError, match="private-error-marker"):
            rag.embed_texts(["private-claim-marker"])
    else:
        assert rag.embed_texts(["private-claim-marker"]) == [vector]
    assert "stage=embedding elapsed_ms=" in caplog.text
    assert f"status={'error' if fails else 'ok'}" in caplog.text
    assert "private-claim-marker" not in caplog.text
    assert "private-error-marker" not in caplog.text
    assert "private-key-marker" not in caplog.text


def test_settings_accepts_google_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    assert Settings(_env_file=None).gemini_api_key == "test-key"


def test_database_filters_tenant_and_effective_date(monkeypatch):
    # Deterministic non-zero vectors exercise SQL filtering without downloading a model.
    monkeypatch.setattr(rag, "embed_texts", lambda texts: [[1.0] + [0.0] * 1023 for _ in texts])
    tenant_id = f"TEST_{uuid4().hex}"
    root = Path(__file__).resolve().parents[1] / "mock-documents"
    rag.ingest_directory(root, tenant_id)
    try:
        june = rag.search(tenant_id, "AN_PHUC_RIVERSIDE", date(2026, 6, 15), "chiết khấu", 100)
        september = rag.search(tenant_id, "AN_PHUC_RIVERSIDE", date(2026, 9, 15), "chiết khấu", 100)
        other = rag.search("OTHER_TENANT", "AN_PHUC_RIVERSIDE", date(2026, 9, 15), "chiết khấu")
        assert {hit["document_id"] for hit in june} == {"DOC_CSBH_2026_01"}
        assert all(hit["effective_to"] == "2026-06-30" for hit in june)
        assert "DOC_CSBH_2026_01" not in {hit["document_id"] for hit in september}
        assert len({hit["document_id"] for hit in september}) == 4
        assert other == []
    finally:
        with psycopg.connect(get_settings().database_url) as connection:
            connection.execute("DELETE FROM doc_chunks WHERE tenant_id = %s", (tenant_id,))
            connection.execute("DELETE FROM documents WHERE tenant_id = %s", (tenant_id,))
            connection.execute("DELETE FROM projects WHERE tenant_id = %s", (tenant_id,))
            connection.execute("DELETE FROM tenants WHERE id = %s", (tenant_id,))
