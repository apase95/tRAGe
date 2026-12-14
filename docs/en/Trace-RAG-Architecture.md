# Architecture and stack

[Home](../../README.md) · [Tiếng Việt](../vi/Trace-RAG-Architecture.vi.md)

## MVP architecture

- **[Indexing](Trace-RAG-IndexingPhase.md):** A Python batch reads JSONL, validates it with Pydantic, creates chunks, and writes vectors. No LangGraph in this phase.
- **[Query](Trace-RAG-QueryPhase.md):** FastAPI accepts questions; LangGraph uses rules to route requests to SQL or vector search. No agent loop.
- **Models:** LangChain calls Google for embeddings and OpenRouter for structured answers. Verify model access, embedding dimensions, structured output, pricing, and data policy before pinning model IDs. Use internal models if traces cannot leave your environment.
- **Storage:** PostgreSQL with `pgvector`, accessed through `psycopg`. Tables: `runs`, `spans`, `chunks`, `ingest_batches`, and `sessions`. Use JSONB for redacted payloads and indexed columns for common filters. Start with exact cosine search; use Docker Compose for local development.
- **Session context:** PostgreSQL keeps `trace_id`, version, and filters by user/project/session with a TTL. No chat history, tool output, or workflow checkpoints.

## Upgrade when measurements justify it

- **Missed error codes or tool names:** Try full-text plus vector search with RRF. Add a reranker only if quality gains justify added latency and cost.
- **Slow queries as the corpus grows:** Try HNSW and recheck recall under metadata filters before switching.
- **Missing context across steps:** Expand from runs to parent, child, and neighboring spans within a token budget.
- **Rules miss compound questions:** Add clarification or a classifier limited to allowed actions. Add checkpointing only if workflows need pause and resume.
- **Slow index updates:** Add queued workers with backpressure, dead-letter handling, and idempotent replay. Keep PostgreSQL as the source of truth.
- **Incomplete or untrusted traces:** Mark completeness, enforce access in the database, audit access, and test for prompt injection. Do not infer causation from event order.

Build order: capture traces and verified outcomes → SQL and evidence → semantic retrieval → [benchmark](Trace-RAG-Benchmark.md) → select one upgrade.
