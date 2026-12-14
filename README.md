# tRAGe

**English** · [Tiếng Việt](README.vi.md)

## Introduction

**tRAGe** helps developers and QA teams check AI agent runs without reading every line of a trace. You can find failed tool calls, compare runs from two agent versions, or count failures. Results include `trace_id` and `span_id` so you can check the original evidence.

The system supports one project that uses τ²-Bench Airline traces. It uses SQL and keyword search by default. It only runs vector search or asks an LLM for an explanation when you request it. Access control across multiple projects, performance under production load, and the quality of LLM output have not been verified.

## Key features

| What do you want to do? | What to use |
| --- | --- |
| Look up or compare runs | Look up a run by `trace_id` or compare runs for the same task across two agent versions. Go to the next page to see more spans if needed. |
| Find similar evidence | Search by supported tool names and signals such as empty results, errors, or retries. If the API does not recognize the search intent, it returns `insufficient_evidence` instead of automatically switching to vector search. |
| Count errors or review all matching spans | Use SQL for supported counts and filtered listings. If the data does not change, use `page.next_offset` to get each page until it is `null`. |
| Ask a follow-up about the current run | Reuse `session_id` to keep the selected run for 30 minutes without storing chat history in the session. |
| Search by vector or request an explanation | Use `retrieval: "vector"` to search with pgvector or `explain: true` to call an LLM. A valid citation ID does not prove that the evidence supports the conclusion. |

## Architecture

<p align="center">
  <img src="public/trage-architecture.svg" width="480" alt="tRAGe indexing and query flows share PostgreSQL and pgvector">
</p>

| Phase | How it works |
| --- | --- |
| [Indexing](docs/vi/Trace-RAG-IndexingPhase.vi.md) | The τ²-Bench adapter keeps only approved metadata. It leaves out conversations, arguments, and raw tool results. The system splits completed runs into chunks. Google creates embeddings for filtered content that is not already in the cache. PostgreSQL and pgvector store evidence and vectors. |
| [Query](docs/vi/Trace-RAG-QueryPhase.vi.md) | FastAPI checks access for each request. LangGraph then uses SQL or searches for evidence. SQL and keyword search do not call a model by default. Vector search uses Google to create an embedding for the question. If you ask for an explanation, the system sends filtered evidence to a chat model through OpenRouter. |

See the [system design](docs/vi/Trace-RAG-Architecture.vi.md) for each component’s role and the data flow.

## Benchmark

Results for **400 Airline runs, 11,920 spans, and 5,528 chunks**.

| Metric | Result | p95 |
| --- | --- | ---: |
| Keyword · Hit@5 | **20/20** questions found at least one labeled span in the top five results | 141 ms |
| Vector · Hit@5 | **18/20** questions found at least one labeled span in the top five results | 1.32 s |
| SQL counts | **5/5** questions returned the correct count | 11 ms |
| Reviewed questions with too little evidence | The system correctly reported insufficient evidence for **6/6** questions | 16 ms |
| Full result audit | **6/6** filters matched the reference set; the largest case retrieved all **890/890** spans | — |

- All **76 fast-path requests** completed without HTTP errors
- All 10 explanations had valid citation IDs, with a p95 of **10.96 s**
- The same reviewed questions were used again after fixes. These are regression test results, not results from a new blind test.

See the [full report](benchmark/FULL-BASELINE-c205a98.vi.md) and [case-level results](benchmark/baselines/c205a98.json).

## Install

Requires Python 3.12, [`uv`](https://docs.astral.sh/uv/), and Docker Compose.

```sh
git clone https://github.com/apase95/tRAGe.git
cd tRAGe
uv sync --locked --python 3.12
docker compose up -d --wait db
uv run --locked python -m trage.indexing migrate
```

## Quick start

**1. Load sample traces.**
- Download the [τ²-Bench Airline data](data/tau2-airline/README.md) and follow the [sample indexing commands](docs/vi/Trace-RAG-IndexingPhase.vi.md)
- Install the `providers` extra and export `GOOGLE_API_KEY` in the terminal where you load the traces to create real embeddings

**2. Start the API.**

```sh
export TRAGE_QUERY_TOKEN='replace-with-a-local-token'
uv run --locked uvicorn trage.api:app
```

**3. List tool errors.**

```sh
curl -fsS http://127.0.0.1:8000/query \
  -H "Authorization: Bearer $TRAGE_QUERY_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"question":"List tool errors","listing":{"status":"error","limit":5}}'
```

Use `/healthz` to check the API process and `/readyz` to check PostgreSQL and pgvector.

## Development

```sh
uv run --locked pytest -q
TRAGE_TEST_DB=1 uv run --locked pytest -q

uv run --locked python -m benchmark.v1_suite \
  --manifest benchmark/v1-reviewed-intents.jsonl --audit --require-pass
```

## Contact

- [GitHub Issues](https://github.com/apase95/tRAGe/issues) — bug reports and feature requests.
- Maintainer: [@apase95](https://github.com/apase95).

## License

The project source code uses the [MIT License](LICENSE). The benchmark data comes from another project. Read the [data source notes](data/tau2-airline/README.md) before you use or share the data.
