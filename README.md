# tRAGe

**English** · [Tiếng Việt](README.vi.md)

**tRAGe is a natural-language assistant for investigating AI agent traces.** It helps developers and QA go from a symptom to the relevant run and execution step without reading every log line.

- **Investigate:** “Where did run R42 fail even though every tool reported OK?”
- **Find similar runs:** “Which runs repeated a search after getting an empty result?”
- **Compare:** “What changed between agent versions on the same task?”
- **Count exactly:** “How many runs timed out last week?” — answered with SQL, not an LLM.

**Status:** MVP design. No runnable release, setup instructions, or benchmark results yet.

## Read next

- [Product and MVP scope](docs/en/Trace-RAG-Business.md)
- [Architecture, stack, and scaling plan](docs/en/Trace-RAG-Architecture.md)
- [Phase 1: Indexing](docs/en/Trace-RAG-IndexingPhase.md) · [Phase 2: Query](docs/en/Trace-RAG-QueryPhase.md)
- [Benchmark plan](docs/en/Trace-RAG-Benchmark.md) · [Implementation plan](docs/en/Trace-RAG-Planning.md)
