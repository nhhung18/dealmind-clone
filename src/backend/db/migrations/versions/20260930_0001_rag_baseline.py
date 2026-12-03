"""baseline: schema RAG có sẵn (rag_schema.sql)

Viết tay, dùng IF NOT EXISTS: database đã chạy `rag_cli init-db` / ingest trước
đó thì migration này không làm gì, dữ liệu cũ giữ nguyên. Không sửa file này —
mọi thay đổi sau đi qua model + autogenerate.

Revision ID: 0001
Revises:
Create Date: 2026-09-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        CREATE EXTENSION IF NOT EXISTS vector;

        CREATE TABLE IF NOT EXISTS tenants (
            id text PRIMARY KEY,
            name text NOT NULL
        );

        CREATE TABLE IF NOT EXISTS projects (
            tenant_id text NOT NULL REFERENCES tenants(id),
            id text NOT NULL,
            name text NOT NULL,
            PRIMARY KEY (tenant_id, id)
        );

        CREATE TABLE IF NOT EXISTS documents (
            tenant_id text NOT NULL,
            project_id text NOT NULL,
            id text NOT NULL,
            title text NOT NULL,
            version text NOT NULL,
            effective_from date NOT NULL,
            effective_to date NOT NULL,
            source_path text NOT NULL,
            PRIMARY KEY (tenant_id, project_id, id),
            FOREIGN KEY (tenant_id, project_id) REFERENCES projects(tenant_id, id),
            CHECK (effective_from <= effective_to)
        );

        CREATE TABLE IF NOT EXISTS doc_chunks (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            tenant_id text NOT NULL,
            project_id text NOT NULL,
            document_id text NOT NULL,
            chunk_index integer NOT NULL,
            source_line integer NOT NULL,
            content text NOT NULL,
            embedding_model text NOT NULL,
            embedding vector(1024) NOT NULL,
            UNIQUE (tenant_id, project_id, document_id, chunk_index),
            FOREIGN KEY (tenant_id, project_id, document_id)
                REFERENCES documents(tenant_id, project_id, id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS doc_chunks_scope_idx
            ON doc_chunks (tenant_id, project_id);
        CREATE INDEX IF NOT EXISTS documents_effective_idx
            ON documents (tenant_id, project_id, effective_from, effective_to);
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS doc_chunks, documents, projects, tenants")
