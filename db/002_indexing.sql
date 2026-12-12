CREATE TABLE IF NOT EXISTS runs (
    trace_id text PRIMARY KEY,
    task_id text NOT NULL,
    source text NOT NULL,
    started_at timestamptz,
    finished_at timestamptz,
    outcome text NOT NULL CHECK (outcome IN ('passed', 'failed', 'unknown'))
);
CREATE TABLE IF NOT EXISTS spans (
    trace_id text REFERENCES runs ON DELETE CASCADE,
    span_id text,
    sequence integer NOT NULL,
    started_at timestamptz,
    kind text NOT NULL,
    tool text,
    status text NOT NULL,
    PRIMARY KEY (trace_id, span_id)
);
CREATE TABLE IF NOT EXISTS chunks (
    trace_id text REFERENCES runs ON DELETE CASCADE,
    chunk_id text,
    span_ids text[] NOT NULL,
    body text NOT NULL,
    content_hash text NOT NULL,
    embedding_model text NOT NULL,
    chunker_version integer NOT NULL,
    embedding vector NOT NULL,
    PRIMARY KEY (trace_id, chunk_id, embedding_model)
);
