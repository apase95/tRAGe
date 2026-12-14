# tRAGe implementation plan

[Home](../../README.md) · [Architecture](Trace-RAG-Architecture.md) · [Tiếng Việt](../vi/Trace-RAG-Planning.vi.md)

## Agreed decisions

- **Local environment:** Run PostgreSQL with pgvector in Docker Compose and Python/FastAPI on the host with `uv`.
- **Models:** Use Google for embeddings and OpenRouter for answer generation through LangChain. LangGraph routes queries; Python batch handles indexing. Configure model IDs through environment variables and verify model access and structured output before finalizing the selection.
- **Credentials:** The user has placed keys in `.env`. At setup, check variable names without printing values; use `GOOGLE_API_KEY` and `OPENROUTER_API_KEY` as the application names. Keep placeholders only in `.env.example`, ignore `.env` in Git, and keep keys out of logs and errors.
- **External data:** Use synthetic fixtures for smoke tests. Do not send τ²-Bench traces to providers before verifying field allowlists, secret/PII masking, and permission to send the data.

## Milestone 1 — Working local foundation

- [ ] Initialize the `uv` project, lock dependencies, add sample configuration, and start PostgreSQL with pgvector through Compose.
- [ ] Start FastAPI and add a readiness check for the database connection and `vector` extension.
- [ ] Smoke-test storage and cosine distance with a test vector. Default tests must make no model API calls.
- [ ] Add opt-in provider smoke tests: embed a synthetic sentence with Google and request a schema-valid object from OpenRouter. Report provider/model and status, never keys or request bodies.
- [ ] Complete this milestone when the API starts, database and pgvector work, and the local smoke test passes. Report both provider checks separately; surface API failures explicitly.

## Later milestones

- **Milestone 2 — Indexing:** Convert a small sample from [τ²-Bench](../../data/tau2-airline/README.md) to run/span JSONL. Verify redaction and idempotent ingestion before scaling to all 400 traces.
- **Milestone 3 — Query:** Use SQL for lookup and counts, pgvector for similar runs, and LangGraph for routing. Use LangChain to generate cited explanations when needed; keep minimal session context.
- **Milestone 4 — Evaluation:** Label evidence spans and run the [benchmark](Trace-RAG-Benchmark.md) for correctness, retrieval, latency, and cost.

This document records the plan; it does not confirm that the environment or API keys work yet.
