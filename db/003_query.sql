CREATE TABLE IF NOT EXISTS query_sessions (
    principal text NOT NULL,
    session_id uuid NOT NULL,
    trace_id text NOT NULL REFERENCES runs ON DELETE CASCADE,
    expires_at timestamptz NOT NULL,
    PRIMARY KEY (principal, session_id)
);
