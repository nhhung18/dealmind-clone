"""Minimal Markdown -> pgvector pipeline for tenant-scoped fact checking."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from time import perf_counter

import psycopg
from openai import APIError, DefaultHttpxClient, OpenAI
from psycopg.rows import dict_row

from backend.config import get_settings

logger = logging.getLogger(__name__)

EMBEDDING_DIMENSIONS = 1024


@dataclass
class Chunk:
    content: str
    source_line: int


@dataclass
class Document:
    document_id: str
    project_id: str
    version: str
    effective_from: date
    effective_to: date
    title: str
    source_path: str
    chunks: list[Chunk]


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    start = perf_counter()
    status = "ok"
    try:
        settings = get_settings()
        if not settings.openai_api_key.strip():
            raise RuntimeError("OPENAI_API_KEY is required for embeddings")
        from backend.services.platform_usage import SERVICE, metered, track_usage_request
        with OpenAI(api_key=settings.openai_api_key, timeout=30, max_retries=2,
                    http_client=DefaultHttpxClient(event_hooks={"request": [track_usage_request]})) as client:
            estimate = {"input_tokens": sum(len(t.encode("utf-8")) for t in texts)}
            with metered("ingestion" if SERVICE.get() == "ingestion" else "embedding", "openai", settings.embedding_model, estimate) as units:
                raw = client.embeddings.create(
                    model=settings.embedding_model, input=texts,
                    dimensions=EMBEDDING_DIMENSIONS, encoding_format="float",
                )
                usage = getattr(raw, "usage", None)
                if usage and isinstance(getattr(usage, "total_tokens", None), int):
                    units["input_tokens"] = usage.total_tokens
        items = sorted(raw.data, key=lambda item: item.index)
        if ([item.index for item in items] != list(range(len(texts)))
                or any(len(item.embedding) != EMBEDDING_DIMENSIONS for item in items)):
            raise ValueError("Embedding model returned an unexpected number or size of vectors")
        return [item.embedding for item in items]
    except APIError as exc:
        status = "error"
        raise RuntimeError(f"OpenAI embedding unavailable ({type(exc).__name__})") from exc
    except Exception:
        status = "error"
        raise
    finally:
        elapsed_ms = (perf_counter() - start) * 1000.0
        logger.info("stage=embedding elapsed_ms=%.2f status=%s", elapsed_ms, status)


def parse_markdown(path: Path) -> Document:
    return parse_markdown_text(path.read_text(encoding="utf-8"), path.as_posix())


def parse_markdown_text(text: str, source: str) -> Document:
    """`source` là đường dẫn file hoặc khoá object storage, ghi vào source_path để trích dẫn."""
    path = Path(source)
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError(f"{path}: missing front matter")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError(f"{path}: unclosed front matter") from exc
    metadata = dict(line.split(":", 1) for line in lines[1:end] if ":" in line)
    metadata = {key.strip(): value.strip() for key, value in metadata.items()}
    required = ("document_id", "project_id", "version", "effective_from", "effective_to")
    if any(not metadata.get(key) for key in required):
        raise ValueError(f"{path}: missing required document metadata")
    start, finish = date.fromisoformat(metadata["effective_from"]), date.fromisoformat(metadata["effective_to"])
    if start > finish:
        raise ValueError(f"{path}: effective_from is after effective_to")

    headings: list[str] = []
    chunks: list[Chunk] = []
    body: list[str] = []
    body_line = end + 2
    table_header: str | None = None
    title = ""

    def prefix() -> str:
        return "\n".join(headings)

    def flush() -> None:
        nonlocal body
        content = "\n".join(body).strip()
        if content:
            chunks.append(Chunk(f"{prefix()}\n{content}", body_line))
        body = []

    for line_number, line in enumerate(lines[end + 1 :], start=end + 2):
        heading = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading:
            flush()
            table_header = None
            level = len(heading.group(1))
            headings = headings[: level - 1] + [line]
            if level == 1 and not title:
                title = heading.group(2)
            continue

        if line.startswith("|"):
            if re.fullmatch(r"\|[\s:|\-]+\|", line):
                continue
            if table_header is None:
                flush()
                table_header = line
            else:
                chunks.append(Chunk(f"{prefix()}\n{table_header}\n{line}", line_number))
            continue

        table_header = None
        if not body and line.strip():
            body_line = line_number
        body.append(line)
        # ponytail: split only at paragraph boundaries; add token-aware splitting if large PDFs arrive.
        if not line.strip() and len("\n".join(body)) > 1600:
            flush()
    flush()
    if not chunks:
        raise ValueError(f"{path}: no content to ingest")
    return Document(
        document_id=metadata["document_id"],
        project_id=metadata["project_id"],
        version=metadata["version"],
        effective_from=start,
        effective_to=finish,
        title=title or path.stem,
        source_path=source,
        chunks=chunks,
    )


def init_db() -> None:
    schema = Path(__file__).with_name("rag_schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(get_settings().database_url) as connection:
        connection.execute(schema)


def ingest_directory(directory: Path, tenant_id: str) -> tuple[int, int]:
    if not tenant_id.strip():
        raise ValueError("tenant_id is required")
    files = sorted(directory.glob("*.md"))
    if not files:
        raise ValueError(f"No Markdown files in {directory}")
    documents = [parse_markdown(path) for path in files]
    if len({(doc.project_id, doc.document_id) for doc in documents}) != len(documents):
        raise ValueError("Duplicate project_id/document_id in input directory")

    chunks = [chunk for doc in documents for chunk in doc.chunks]
    vectors = []
    for offset in range(0, len(chunks), 16):
        vectors.extend(embed_texts([chunk.content for chunk in chunks[offset : offset + 16]]))

    init_db()
    with psycopg.connect(get_settings().database_url) as connection:
        connection.execute(
            "INSERT INTO tenants (id, name) VALUES (%s, %s) ON CONFLICT (id) DO NOTHING",
            (tenant_id, tenant_id),
        )
        index = 0
        for doc in documents:
            connection.execute(
                "INSERT INTO projects (tenant_id, id, name) VALUES (%s, %s, %s) "
                "ON CONFLICT (tenant_id, id) DO NOTHING",
                (tenant_id, doc.project_id, doc.project_id),
            )
            connection.execute(
                "INSERT INTO documents (tenant_id, project_id, id, title, version, effective_from, effective_to, source_path) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (tenant_id, project_id, id) DO UPDATE SET "
                "title = EXCLUDED.title, version = EXCLUDED.version, "
                "effective_from = EXCLUDED.effective_from, effective_to = EXCLUDED.effective_to, "
                "source_path = EXCLUDED.source_path",
                (tenant_id, doc.project_id, doc.document_id, doc.title, doc.version,
                 doc.effective_from, doc.effective_to, doc.source_path),
            )
            connection.execute(
                "DELETE FROM doc_chunks WHERE tenant_id = %s AND project_id = %s AND document_id = %s",
                (tenant_id, doc.project_id, doc.document_id),
            )
            for chunk_index, chunk in enumerate(doc.chunks):
                connection.execute(
                    "INSERT INTO doc_chunks "
                    "(tenant_id, project_id, document_id, chunk_index, source_line, content, embedding_model, embedding) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector)",
                    (tenant_id, doc.project_id, doc.document_id, chunk_index, chunk.source_line,
                     chunk.content, get_settings().embedding_model, json.dumps(vectors[index])),
                )
                index += 1
    return len(documents), len(chunks)


def reembed_documents(tenant_id: str) -> int:
    """Replace old vectors atomically for one tenant, preserving chunk IDs and citations."""
    if not tenant_id.strip():
        raise ValueError("tenant_id is required")
    settings = get_settings()
    with psycopg.connect(settings.database_url, row_factory=dict_row) as connection:
        chunks = connection.execute(
            "SELECT c.id, c.content FROM doc_chunks c JOIN documents d "
            "ON (d.tenant_id, d.project_id, d.id) = (c.tenant_id, c.project_id, c.document_id) "
            "WHERE c.tenant_id = %s AND c.embedding_model <> %s AND d.index_status = 'ready' "
            "ORDER BY c.project_id, c.document_id, c.chunk_index FOR UPDATE OF c, d",
            (tenant_id, settings.embedding_model),
        ).fetchall()
        for offset in range(0, len(chunks), 16):
            batch = chunks[offset:offset + 16]
            vectors = embed_texts([chunk["content"] for chunk in batch])
            for chunk, vector in zip(batch, vectors, strict=True):
                connection.execute(
                    "UPDATE doc_chunks SET embedding_model = %s, embedding = %s::vector "
                    "WHERE tenant_id = %s AND id = %s",
                    (settings.embedding_model, json.dumps(vector), tenant_id, chunk["id"]),
                )
    return len(chunks)


def search(tenant_id: str, project_id: str, session_date: date, query: str, limit: int = 12) -> list[dict]:
    from backend.services.ai_tracing import span
    from backend.services.platform_usage import service_scope, tenant_scope
    with tenant_scope(tenant_id), service_scope("embedding"), span("retrieval", tenant_id=tenant_id):
        return _search(tenant_id, project_id, session_date, query, limit)


def _search(tenant_id: str, project_id: str, session_date: date, query: str, limit: int) -> list[dict]:
    if not tenant_id.strip() or not project_id.strip() or not query.strip():
        raise ValueError("tenant_id, project_id, and query are required")
    if limit < 1:
        raise ValueError("limit must be positive")
    vector = json.dumps(embed_texts([query])[0])
    # ponytail: exact code/price boost scans this small project corpus; add a text index when it grows.
    exact = re.search(r"\b[A-Z]-\d{2}\.\d{2}\b|\b\d{1,3}(?:\.\d{3}){2,}\b", query)
    exact_pattern = f"%{exact.group()}%" if exact else None
    start = perf_counter()
    status = "ok"
    try:
        with psycopg.connect(get_settings().database_url, row_factory=dict_row) as connection:
            return connection.execute(
                "SELECT c.id AS chunk_id, c.document_id, c.content, c.source_line, "
                "d.source_path, d.version, d.effective_from::text AS effective_from, "
                "d.effective_to::text AS effective_to, 1 - (c.embedding <=> %s::vector) AS similarity "
                "FROM doc_chunks c JOIN documents d "
                "ON (d.tenant_id, d.project_id, d.id) = (c.tenant_id, c.project_id, c.document_id) "
                "WHERE c.tenant_id = %s AND c.project_id = %s AND c.embedding_model = %s "
                "AND d.index_status = 'ready' AND d.effective_from <= %s AND d.effective_to >= %s "
                "ORDER BY CASE WHEN %s::text IS NOT NULL AND c.content ILIKE %s THEN 0 ELSE 1 END, "
                "c.embedding <=> %s::vector LIMIT %s",
                (vector, tenant_id, project_id, get_settings().embedding_model,
                 session_date, session_date, exact_pattern, exact_pattern, vector, limit),
            ).fetchall()
    except Exception:
        status = "error"
        raise
    finally:
        elapsed_ms = (perf_counter() - start) * 1000.0
        logger.info("stage=rag_db elapsed_ms=%.2f status=%s", elapsed_ms, status)
