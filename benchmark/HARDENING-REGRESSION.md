# Query and ingest hardening regression

**Result:** No retrieval metric regression in the repeated pilot protocol. The independent quality gate remains open: disjoint-task keyword Recall@5 is 74.95%, below 80%.

## Query

Compare PR #10 baseline code with the paginated, diagnostic-filtered implementation using identical recent index rows per corpus. FastAPI HTTP, PostgreSQL/pgvector, five workers, chat off. Pilot vector queries reuse the same 20 real Google query vectors in both variants. The holdout is keyword-only with placeholder vectors in the required storage column; keyword never reads them.

| Group | Cases | Recall@5 before → after | Hit@5 after | p95 after |
| --- | ---: | ---: | ---: | ---: |
| Pilot keyword | 20 | 86.34% → 86.34% | 20/20 | 175.81 ms |
| Disjoint-task keyword | 19 | 74.95% → 74.95% | 19/19 | 209.77 ms |
| Pilot vector, replayed query vectors | 20 | 31.60% → 31.60% | 12/20 | 233.15 ms, excluding Google |

All 57 structured cases (lookup, count, compare and abstention) passed; zero HTTP errors across 116 candidate requests. The isolated Google query-embedding sample had 20 calls and p95 1,330.49 ms; this is not an end-to-end vector p95. Existing synthetic E2E regressions cover a late error after span 20 and retry after an empty result. The pilot labels were derived from metadata, not independently reviewed.

## Indexing

The real Google Free Tier pilot indexed 48 runs, 1,502 spans and 714 chunks via production cross-run cache and pacing: 133 document vectors across 47 successful batches in 133.82 seconds, including pacing. Input was allowlisted chunk text only. Full pilot replay used zero embeddings. No paid fallback, chat or 400-run live indexing was attempted. Provider billing was not reconciled.
