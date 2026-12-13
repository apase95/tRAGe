# tRAGe

**English** · [Tiếng Việt](README.vi.md)

**tRAGe is a natural-language assistant for investigating AI agent traces.** It helps developers and QA go from a symptom to the relevant run and execution step without reading every log line.

- **Investigate:** “Where did run R42 fail even though every tool reported OK?”
- **Find similar runs:** “Which runs repeated a search after getting an empty result?”
- **Compare:** “What changed between agent versions on the same task?”
- **Count exactly:** “How many runs failed?” — answered with SQL, not an LLM. Arbitrary time windows and timeout counts are not supported.

**Status:** [Internal MVP v1 accepted](benchmark/MVP-V1-SIGNOFF.vi.md) for a single Airline project. The [baseline](benchmark/FULL-BASELINE-c205a98.vi.md) records measured SQL, keyword retrieval, abstention, and complete audit pagination. It does not certify chat, vector retrieval, multi-project access, or production load.

## Run locally

```bash
uv sync --locked --python 3.12
docker compose up -d --wait db
uv run --locked uvicorn trage.api:app
```

- `GET /healthz` checks the API; `GET /readyz` checks PostgreSQL and pgvector. The Compose DB listens on `127.0.0.1:55433`.
- `uv run --locked pytest -q` runs without provider credentials. Add `TRAGE_TEST_DB=1` to include the local pgvector test.
- For a live provider smoke test, put the keys and model IDs from `.env.example` in `.env`, then run `uv run --locked --extra providers python -m trage.smoke_providers`. It sends synthetic input only. The decision check uses OpenRouter Decisions (`noul`, `choice`, `score`). Set `OPENROUTER_SMOKE_MODEL` to additionally check a separate chat model for structured answers.

## Try a trace

- Follow [Indexing](docs/en/Trace-RAG-IndexingPhase.md) to migrate, adapt, and ingest a small sample. Ingest uses the Google embedding provider.
- Follow [Query](docs/en/Trace-RAG-QueryPhase.md) to configure the bearer token and call `POST /query`. Keyword evidence is the default; model-generated explanations are opt-in.
- See the [reviewed acceptance run](benchmark/V1-REVIEWED-ACCEPTANCE.vi.md) and [regression recheck](benchmark/V1-DIAGNOSTIC-RECHECK.vi.md). Against the 400-run corpus, `uv run --locked python -m benchmark.v1_suite --manifest benchmark/v1-reviewed-intents.jsonl --audit --require-pass` checks the evidence-only gates without model calls. A limited preview is reported separately from complete audit pagination.

## Read next

- [Product and MVP scope](docs/en/Trace-RAG-Business.md)
- [Architecture, stack, and scaling plan](docs/en/Trace-RAG-Architecture.md)
- [Phase 1: Indexing](docs/en/Trace-RAG-IndexingPhase.md) · [Phase 2: Query](docs/en/Trace-RAG-QueryPhase.md)
- [Benchmark plan](docs/en/Trace-RAG-Benchmark.md) · [Implementation plan](docs/en/Trace-RAG-Planning.md)
