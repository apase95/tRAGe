# Phase 1 — Indexing

[Home](../../README.md) · [Architecture](Trace-RAG-Architecture.md) · [Tiếng Việt](../vi/Trace-RAG-IndexingPhase.vi.md)

```mermaid
flowchart TD
    A([Trace JSONL redacted at source]) --> B[Validate schema and mask secrets]
    B --> C[Store runs and spans in PostgreSQL]
    C --> D[Create run and span-group chunks]
    D --> E[Batch embeddings with LangChain]
    E --> F[(Store chunks and vectors in pgvector)]
    classDef focus fill:#f6e7e1,stroke:#bf4520,color:#2d3142
    class D focus
```

## Run a τ²-Bench sample

```bash
uv sync --locked --extra providers
docker compose up -d --wait db
uv run --locked python -m trage.indexing migrate
sample=$(mktemp)
uv run --locked python -m trage.indexing adapt \
  data/tau2-airline/gpt-4.1.json --source gpt-4.1 --limit 1 > "$sample" &&
uv run --locked --extra providers python -m trage.indexing ingest "$sample"
rm -f "$sample"
```

- `adapt` runs offline and emits allowlisted metadata only. It drops conversations, tool arguments, raw results, benchmark answers and unknown tool names. `ingest` sends **filtered chunk text** to Google; configure `GOOGLE_API_KEY` and optionally `GOOGLE_EMBEDDING_MODEL`.
- Each JSONL group starts with a run header. Repeat the current header to append late spans. Unfinished runs are stored but not indexed. Failures yield a nonzero exit; transactions cover individual runs, not previously committed runs in the same file.
- Run offline E2E tests with a real database using `TRAGE_TEST_DB=1 uv run --locked pytest -q`. The test suite substitutes fixture vectors; the live Google smoke check runs separately.

## Current adapter limits

- Supports τ²-Bench Airline only. Explicit tool results, retry causes and narrow text-error patterns map to allowlisted codes only. Arguments, fingerprints, and error text are never stored. Rerun `migrate`, `adapt`, and `ingest` to populate the new fields and update affected chunks.
- Embeddings are reused across runs by exact content hash and model. Ingest starts Google only for cache misses, paces by text count (`GOOGLE_EMBED_TEXTS_PER_MINUTE`, default 60 per process), and retries recognized 429/5xx responses up to twice. Requests have a 20-second SDK timeout. This is not a shared quota limiter or a daily cap; avoid parallel ingesters on one key.
- Streaming is per run; one run is held in memory. No file checkpoints, queue, snapshot-based span deletion, or model cutover workflow. Independent gold labels are not ready.

## Input

- Capture JSONL from a model/tool wrapper, one `run` or `span` per line. Do not collect private model reasoning. Add a Langfuse or OpenTelemetry adapter later if needed.
- **Run:** `trace_id`, `task_id`, agent version, timestamps, outcome, and verification. Mark unverified outcomes `unknown`.
- **Span:** `span_id`, parent, sequence, time, model/tool name, duration, status, retries, and redacted input/output.

```jsonl
{"schema_version":1,"type":"run","trace_id":"r42","task_id":"t17","agent_version":"v2","outcome":"failed","verification":{"status":"verified","reason":"Missing citation"}}
{"schema_version":1,"type":"span","trace_id":"r42","span_id":"s03","sequence":3,"kind":"tool","name":"search_docs","duration_ms":183,"status":"ok","output_summary":"0 results"}
```

## Build and store the index

- Read line by line. Normalize timestamps to UTC and validate schemas, IDs, enums, and sizes. Mask secrets and PII before storage or provider calls. Quarantine invalid records by ID and reason; do not log raw payloads.
- Index finalized runs only. Create one templated `run_summary`, plus `span_group` chunks for errors, timeouts, retries, empty results, or decisive steps. Start at 250–500 tokens per chunk, favor span boundaries, and mark truncated output.
- Embed task, tool, and symptom text. Keep IDs, times, and versions as metadata. Store `chunk_id`, `trace_id`, span IDs, text hash, model, and chunker version alongside the vector.
- Use stable IDs and content hashes to embed only new or changed text. Refresh metadata even when text is unchanged. Replace the chunk set for a run in one transaction and remove stale chunks.

## Large updates

- Stream batches, checkpoint by batch/cursor, commit in small groups, and retry with backoff. Refresh only the affected run when a span arrives late. Track backlog and time to searchable.
- Collapse repeated logs and retries; skip indexing heartbeats and binary payloads. Keep rare failures and successful counterexamples. Do not sample records used for exact counts. Apply retention to both spans and their derived chunks.
- For an embedding model change, build and validate a parallel index before switching. Never mix vectors from different models.
