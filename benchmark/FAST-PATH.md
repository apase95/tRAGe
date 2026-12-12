# Evidence-first follow-up / Nghiệm thu fast path

## Measured `/query` fast path

Local Uvicorn and PostgreSQL/pgvector; isolated schema; Google `gemini-embedding-001`; one τ²-Bench Airline run per source model (six chunks). Two tool-name questions repeated five times per strategy plus ten SQL counts, with a five-worker HTTP client. OpenRouter Chat was configured but not requested. The database used the new chunk format and was removed after the probe.

| Path | Requests | p50 | p95 | Recall@5 |
| --- | ---: | ---: | ---: | ---: |
| SQL count | 10 | 9.16 ms | 10.15 ms | n/a |
| Keyword, evidence only | 10 | 17.25 ms | 103.93 ms | 1.00 |
| Vector, evidence only | 10 | 508.43 ms | 1,361.85 ms | 1.00 |

- 30/30 matched expected route/status/count where applicable; zero HTTP errors and zero generation calls. Vector embedding stage p95 was 1,334.11 ms. `db_and_local_ms` is the inclusive residual after provider calls, not pure SQL timing.
- This sample passes the five-second fast-path target **at this corpus size only**. There are only two distinct semantic questions, with exact tool names and outcome filters. Repetitions probe concurrency, not independent accuracy. The earlier ~16 s probe included chat and is not a controlled before/after comparison.
- SQL/keyword make no paid provider calls on the fast path. Vector makes one embedding call per request in this probe. Token usage, billed cost, and load at 10k/100k chunks remain unmeasured.

## Debug signals / Tín hiệu mới

Across all 400 source runs, adapter-only processing emitted 103 `empty_result` results and six calls with `retry_count > 0`. No explicit allowlisted timeout code was captured; narrative or ambiguous errors remain unknown. The adapter recognizes explicit structured timeout codes and compares matching tool arguments only in memory. It stores neither arguments, their fingerprints, nor raw output. Re-run `migrate`, `adapt` and `ingest` for existing data to populate these fields and rebuild changed chunks.

## Gold-set gate / Điều kiện nghiệm thu chất lượng

The fixture in `mvp-smoke.jsonl` is a wiring test, not an independent gold set. Build a separate 40–60 question set from redacted source records **before viewing retrieval output**:

1. Sample by task family and outcome; keep repeated trials and the same `task_id` in one split. Include lookup, counts, comparison, symptom search and at least several unsupported/no-evidence cases.
2. Record each expected route/status, exact result where applicable, and acceptable `(trace_id, span_id)` evidence. Have a second reviewer resolve ambiguous labels and verify support for claims separately from citation-ID validity.
3. Freeze the held-out JSONL and use `uv run --locked python -m trage.evaluate <cases.jsonl> --concurrency 5`. Compare keyword and vector on the same questions. For semantic cases include `gold_spans`; for abstention include the expected `insufficient_evidence` status and reason where stable. Do not add questions or answers to the index.
4. Report span Recall@5 (target ≥0.80), correctness, citation support, abstention, p95 and errors by route. Measure load separately at larger corpus sizes; capture provider token usage and pricing before claiming unit cost.

Scope remains single-project internal use. Multi-user access, arbitrary count filters and matched-trial comparisons are not included. Tickets #3 and #4 remain open while these acceptance gates are outstanding.
