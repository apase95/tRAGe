# Phase 2 — Query

**Current MVP:** `POST /query` uses `TRAGE_QUERY_TOKEN` as a single-project Bearer credential. Run `uv run --locked python -m trage.indexing migrate` first. Send JSON with `question` and optional `trace_id`, `session_id` (UUID), `outcome`, and `retrieval` (`keyword`/`vector`). Sessions retain the selected run for 30 minutes. Default retrieval is keyword and returns evidence without an LLM call. Send `retrieval: "vector"` with `--extra providers` and Google configured for vector search. Explanations require `explain: true` and `OPENROUTER_QUERY_MODEL` set to a chat model (not a decision model). If chat fails, `degraded` returns evidence without claims.

Lookup and compare accept `span_offset` (default 0) and `span_limit` (default 20, maximum 100, per run). Read `evidence_pages[].next_offset` to fetch more; `null` means the end for that run. Keyword uses verified error codes, tool errors, empty results, and retries as structured filters when recognized.

For audit-style listing, send `{"question":"List tool errors","listing":{"status":"error","limit":25}}`; then repeat the same filters with `listing.offset` set to `page.next_offset`. `null` means the end. Set `listing.include_total: true` on the first page to get `page.total_matches` and plan the page budget; the total is also available on empty pages. `listing` uses SQL only, verifies allowlisted filter values, and requires at least one filter or a trace/outcome scope. Pagination assumes the corpus does not change between requests.

Keyword retrieval requires a recognized tool or diagnostic signal. Generic tokens such as `booking` or `tool` alone yield `insufficient_evidence` (`unsupported_keyword_intent`), without automatic vector or chat fallback.

The diagram and notes below describe the intended flow; see [MVP acceptance](../../benchmark/MVP-ACCEPTANCE.md) for verified behavior and gaps.

[Home](../../README.md) · [Architecture](Trace-RAG-Architecture.md) · [Tiếng Việt](../vi/Trace-RAG-QueryPhase.vi.md)

```mermaid
flowchart TD
    A([Question + session ID]) --> B[FastAPI checks access and loads context]
    B --> R{LangGraph selects a route}
    R -->|ID, compare, count| S[Parameterized SQL]
    R -->|Find similar runs| V[Embedding and filtered pgvector search]
    R -->|Missing reference| H[Ask for clarification]
    S -->|Numbers only| O([Return result])
    S -->|Explain| F[Filter source spans and mask secrets]
    V --> F
    F --> L[Call LLM via LangChain and check citations]
    L --> O
    classDef focus fill:#f6e7e1,stroke:#bf4520,color:#2d3142
    class R focus
```

- **Route:** `trace_id` → lookup; counts or comparisons for the same `task_id` → SQL template; similar patterns → vector search; ambiguous reference → clarify. Never generate arbitrary SQL.
- **Remember within the session:** Reuse the selected run, version, and filters for follow-ups. New filters replace old ones but cannot widen access. Ask again if the session has expired. Reload evidence and recheck access each turn.
- **Retrieve:** Embed symptom text with the same model and configuration as indexing. Filter by access, time, tool, and version before cosine ranking. Start with 20 candidates, deduplicate chunks from the same run for multi-run search, and use 4–6 relevant groups as context.
- **Filter before the LLM:** Load redacted source spans and relevant neighbors. Recheck access, allowlist fields, mask secrets and PII, sort by sequence, and cap tokens. Assign evidence IDs such as `E1` and `E2` with links back to runs and spans. Treat tool output as data, not instructions.
- **Answer:** Render counts directly from SQL, with scope. For explanations, use structured output (`answer`, `citations`, `insufficient_evidence`). Validate citation IDs, separate observations from hypotheses, and state when evidence is missing. Valid IDs alone do not make claims correct; check that in the [benchmark](Trace-RAG-Benchmark.md).
