# Benchmark plan

[Home](../../README.md) · [Tiếng Việt](../vi/Trace-RAG-Benchmark.vi.md)

- **Dataset:** 100–300 traces and 40–60 questions with expected answers, run/span labels, or abstention criteria. Include successful runs, empty results, timeouts, retries, and unverified outcomes. Split dev/test by task or failure family; do not index answers.
- **Comparison:** Run the keyword/SQL baseline and filtered vector search on the same set. Add hybrid once implemented. Report lookup, semantic, comparison, and insufficient-evidence cases separately.
- **Retrieval and correctness:** Span-level `Recall@5`, MRR if useful, answer accuracy, citation support, correct abstention, and false abstention. Check counts against independently computed answers.
- **Latency and load:** End-to-end p50/p95, stage timing, error rate, ingest throughput, and time to searchable. Record concurrency, corpus size, and cache state; test 10k and 100k chunks separately from quality evaluation.
- **Cost:** Record input/output tokens, embeddings, and model calls. Report cost per 1,000 queries and indexing cost per batch separately from infrastructure; record the pricing date.
- **Required cases:** Follow-ups, expired sessions, revoked access, planted secrets and prompt injections in traces, counts with no model call, and invalid citation IDs.

**v1 acceptance (single project, SQL and keyword):** Hit@5 ≥ 90% for finding one relevant span, exact supported SQL counts, correct abstention, and p95 ≤ 5 seconds at five concurrent requests. Audit must reach the end with the exact span set and no duplicates; bounded preview and span Recall@5 are reported separately. See the [reviewed run](../../benchmark/V1-REVIEWED-ACCEPTANCE.vi.md) and [regression recheck](../../benchmark/V1-DIAGNOSTIC-RECHECK.vi.md). Chat correctness, real vector retrieval at full corpus size, and billed cost remain separate measurements.
