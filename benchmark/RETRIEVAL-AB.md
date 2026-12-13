# Retrieval A/B — Airline

Compared `66f2215` (all-terms lexical query) against tool aliases, structured tool-result/signal matching, OR lexical fallback, and keyword deduplication. Dedup drops only candidates that add no span evidence, not distinct spans with equal text. The final vector path is unchanged.

| Corpus | Runs / chunks | Semantic cases | Keyword Recall@5 | Hit@5 / MRR@5 | p95 old → new |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pilot | 48 / 714 | 20 | 0.00 → **0.8634** | 0 → 1.00 / 0 → 1.00 | 67.83 → 101.57 ms |
| Disjoint tasks | 28 / 374 | 19 | 0.00 → **0.7495** | 0 → 1.00 / 0 → 1.00 | 71.49 → 79.77 ms |

- Final keyword A/B used HTTP and actual PostgreSQL, five workers, identical prompt sets and rows within each baseline/candidate pair. Stub vectors were used only to populate a required storage field; keyword does not read them. Neither Google nor OpenRouter was called in the final keyword runs. Lookup, comparison, counts and abstention passed 30/30 on pilot and 27/27 on disjoint data. No HTTP errors in those runs.
- The disjoint corpus is generated from 18 task IDs outside the pilot's 32. Questions still come from the same source-metadata templates and are not independently reviewed or a test of novel phrasing. All eight imperfect-recall semantic questions on each corpus had more than five annotated spans. The endpoint returns five chunks (not all matching spans). Hit@5 and MRR measure the first useful evidence, not evidence completeness.
- **Rejected vector change:** With the same real Google `gemini-embedding-001` document/query vectors reused for both variants, the initial vector dedup experiment decreased pilot Recall@5 from 0.3160 to 0.2660, Hit@5 from 0.60 to 0.55, and MRR@5 from 0.4242 to 0.3992. Vector ranking/dedup reverted to baseline, no hybrid or reranker added. This A/B does not remeasure the Google call inside HTTP latency; 20 query embeddings were measured separately (p95 1.43 s). No vector evaluation on the disjoint set.

Reproduce case generation with `uv run --locked python -m benchmark.prepare_pilot <directory>` or add `--holdout` for the disjoint set. The benchmark runner supports selecting `semantic_modes=("keyword",)` in a Python harness to avoid provider calls. Validate the held-out corpus and labels with independently authored wording before using this as a production quality gate. Report first useful evidence separately from bulk/audit queries, which need pagination or an explicit larger evidence budget.
