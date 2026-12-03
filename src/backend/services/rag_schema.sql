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
