# Product and MVP scope

[Home](../../README.md) · [Tiếng Việt](../vi/Trace-RAG-Business.vi.md)

- **For:** Developers, QA, and AI agent operators.
- **Goal:** Shorten the path from symptom to evidence. Claims about a run should point to the relevant `trace_id` and `span_id`.
- **Use when:** Investigating a run, finding similar failures, comparing versions on the same task, or retrieving a well-defined metric.
- **MVP scope:** One team and one document-search agent with 2–3 tools. Read-only, with follow-up questions within a session.
- **Out of scope:** Replacing observability, repairing agents, rerunning tools, or asserting root cause from incomplete traces. A tool reporting `ok` does not mean the task succeeded.

Next: [Architecture and stack](Trace-RAG-Architecture.md).
