"""Index a run atomically; unchanged chunks reuse their existing embeddings."""

import argparse
import json
import math
import os
import sys
from collections import deque
from itertools import islice
from pathlib import Path
from time import monotonic, sleep

import psycopg

from trage.api import database_url
from trage.google_embeddings import google_embeddings
from trage.trace_adapter import Run, Span, adapt_one, digest, simulations

CHUNKER_VERSION = 3
MIGRATION = Path(__file__).resolve().parents[1] / "db" / "002_indexing.sql"


def chunks(run, spans):
    kinds = sorted({s.kind for s in spans})
    tools = sorted({s.tool for s in spans if s.tool})
    yield (
        "summary",
        [s.span_id for s in spans],
        (
            f"Airline run outcome: {run.outcome}. Steps: {len(spans)}. "
            f"Kinds: {', '.join(kinds)}. Tools: {', '.join(tools)}. "
            f"Tool errors: {sum(s.status == 'error' for s in spans)}."
        ),
    )
    for i, span in enumerate(spans):
        if span.kind not in {"tool_call", "tool_result"}:
            continue
        group = spans[max(0, i - 1) : i + 2]
        body = "; ".join(
            " ".join(
                part
                for part in (
                    s.kind,
                    s.tool,
                    s.status,
                    s.result_signal if s.result_signal != "unknown" else None,
                    s.error_code,
                    f"retry_count {s.retry_count}" if s.retry_count else None,
                    f"retry_after {s.retry_after}" if s.retry_after else None,
                )
                if part
            )
            for s in group
        )
        yield f"span:{span.span_id}", [s.span_id for s in group], body


def index_run(conn, run, incoming, model, embed):
    with conn.transaction():
        conn.execute(
            """INSERT INTO runs VALUES (%s,%s,%s,%s,%s,%s)
            ON CONFLICT (trace_id) DO UPDATE SET task_id=excluded.task_id,
            started_at=excluded.started_at, finished_at=excluded.finished_at, outcome=excluded.outcome""",
            (
                run.trace_id,
                run.task_id,
                run.source,
                run.started_at,
                run.finished_at,
                run.outcome,
            ),
        )
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO spans (trace_id,span_id,sequence,started_at,kind,tool,status,result_signal,error_code,retry_count,retry_after)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (trace_id,span_id) DO UPDATE SET sequence=excluded.sequence,
                started_at=excluded.started_at, kind=excluded.kind, tool=excluded.tool, status=excluded.status,
                result_signal=excluded.result_signal,error_code=excluded.error_code,retry_count=excluded.retry_count,retry_after=excluded.retry_after""",
                [
                    (
                        s.trace_id,
                        s.span_id,
                        s.sequence,
                        s.started_at,
                        s.kind,
                        s.tool,
                        s.status,
                        s.result_signal,
                        s.error_code,
                        s.retry_count,
                        s.retry_after,
                    )
                    for s in incoming
                ],
            )
        if run.finished_at is None:
            conn.execute("DELETE FROM chunks WHERE trace_id=%s", (run.trace_id,))
            return 0
        spans = [
            Span(
                trace_id=run.trace_id,
                span_id=s,
                sequence=q,
                started_at=t,
                kind=k,
                tool=n,
                status=z,
                result_signal=signal,
                error_code=code,
                retry_count=retries,
                retry_after=previous,
            )
            for s, q, t, k, n, z, signal, code, retries, previous in conn.execute(
                """SELECT span_id,sequence,started_at,kind,tool,status,result_signal,error_code,retry_count,retry_after FROM spans
                     WHERE trace_id=%s ORDER BY sequence, split_part(span_id, ':', 2)::integer, span_id""",
                (run.trace_id,),
            )
        ]
        desired = [
            (key, ids, text, digest(text)) for key, ids, text in chunks(run, spans)
        ]
        cached = dict(
            conn.execute(
                """SELECT DISTINCT ON (content_hash) content_hash,embedding::text FROM chunks
                   WHERE embedding_model=%s AND content_hash=ANY(%s)
                   ORDER BY content_hash,trace_id,chunk_id""",
                (model, [h for _, _, _, h in desired]),
            )
        )
        missing = {h: text for _, _, text, h in desired if h not in cached}
        for batch in _batches(missing.items(), 32):
            vectors = embed([text for _, text in batch])
            if len(vectors) != len(batch):
                raise ValueError("unexpected embedding count")
            for (h, _), vector in zip(batch, vectors, strict=True):
                if not vector or not all(math.isfinite(x) for x in vector):
                    raise ValueError("invalid vector")
                cached[h] = f"[{','.join(map(str, vector))}]"
        if len({cached[h].count(",") for _, _, _, h in desired}) != 1:
            raise ValueError("inconsistent vector dimensions")
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO chunks VALUES (%s,%s,%s,%s,%s,%s,%s,%s::vector)
                ON CONFLICT (trace_id,chunk_id,embedding_model) DO UPDATE SET span_ids=excluded.span_ids,
                body=excluded.body, content_hash=excluded.content_hash, chunker_version=excluded.chunker_version,
                embedding=excluded.embedding WHERE (chunks.span_ids,chunks.content_hash,chunks.chunker_version)
                IS DISTINCT FROM (excluded.span_ids,excluded.content_hash,excluded.chunker_version)""",
                [
                    (run.trace_id, key, ids, text, h, model, CHUNKER_VERSION, cached[h])
                    for key, ids, text, h in desired
                ],
            )
        conn.execute(
            "DELETE FROM chunks WHERE trace_id=%s AND embedding_model=%s AND NOT (chunk_id=ANY(%s))",
            (run.trace_id, model, [key for key, _, _, _ in desired]),
        )
        return len(missing)


def _batches(items, size):
    iterator = iter(items)
    while batch := list(islice(iterator, size)):
        yield batch


def read_runs(path):
    # A repeated run header permits late spans.
    run = None
    spans = {}
    with path.open("rb") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            if type(row.get("schema_version")) is not int or row["schema_version"] != 1:
                raise ValueError("unsupported schema version")
            if row.get("type") == "run":
                if run is not None:
                    yield run, list(spans.values())
                run, spans = Run.model_validate(row), {}
            elif row.get("type") == "span" and run is not None:
                span = Span.model_validate(row)
                if span.trace_id != run.trace_id or (
                    span.span_id in spans and spans[span.span_id] != span
                ):
                    raise ValueError("conflicting span")
                spans[span.span_id] = span
            else:
                raise ValueError("missing run header or unknown record type")
        if run is not None:
            yield run, list(spans.values())


def google_embedder(model):
    return google_embeddings(model).embed_documents


def is_transient(exc):
    while exc is not None:
        code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
        if code in (429, 500, 502, 503, 504):
            return True
        exc = exc.__cause__
    return False


def paced_embedder(factory, *, texts_per_minute, clock=monotonic, wait=sleep):
    if texts_per_minute < 32:
        raise ValueError("GOOGLE_EMBED_TEXTS_PER_MINUTE must be at least 32")
    sent = deque()
    embed = None

    def run(texts):
        nonlocal embed
        if not 1 <= len(texts) <= texts_per_minute:
            raise ValueError("invalid embedding batch size")
        if embed is None:
            embed = factory()
        for attempt in range(3):
            while True:
                now = clock()
                while sent and now - sent[0][0] >= 61:
                    sent.popleft()
                if sum(count for _, count in sent) + len(texts) <= texts_per_minute:
                    break
                wait(max(0.05, 61 - (now - sent[0][0])))
            sent.append((clock(), len(texts)))
            try:
                return embed(texts)
            except Exception as exc:
                if attempt == 2 or not is_transient(exc):
                    raise
                wait(2 ** (attempt + 1))

    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    adapt = commands.add_parser("adapt")
    adapt.add_argument("input", type=Path)
    adapt.add_argument("--source", choices=["gpt-4.1", "o4-mini"], required=True)
    adapt.add_argument("--limit", type=int)
    commands.add_parser("migrate")
    ingest = commands.add_parser("ingest")
    ingest.add_argument("input", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "adapt":
            if args.limit is not None and args.limit <= 0:
                parser.error("--limit must be positive")
            rejected = 0
            count = 0
            for number, raw in enumerate(
                islice(simulations(args.input), args.limit), 1
            ):
                try:
                    run, spans = adapt_one(raw, args.source)
                except (ValueError, TypeError, KeyError, AttributeError):
                    print(
                        f"Rejected simulation #{number}: invalid record",
                        file=sys.stderr,
                    )
                    rejected += 1
                    continue
                count += 1
                for record in (run, *spans):
                    print(record.model_dump_json())
            if not count:
                print("No valid simulations found", file=sys.stderr)
            return int(bool(rejected) or not count)
        if args.command == "migrate":
            with psycopg.connect(database_url()) as conn:
                conn.execute(MIGRATION.read_text())
                conn.execute(MIGRATION.with_name("003_query.sql").read_text())
                conn.execute(MIGRATION.with_name("004_debug_signals.sql").read_text())
                conn.execute(
                    MIGRATION.with_name("005_retrieval_support.sql").read_text()
                )
            return 0
        model = os.getenv("GOOGLE_EMBEDDING_MODEL", "gemini-embedding-001")
        embed = paced_embedder(
            lambda: google_embedder(model),
            texts_per_minute=int(os.getenv("GOOGLE_EMBED_TEXTS_PER_MINUTE", "60")),
        )
        with psycopg.connect(database_url(), autocommit=True) as conn:
            count = total = 0
            for run, spans in read_runs(args.input):
                total += index_run(conn, run, spans, model, embed)
                count += 1
        print(f"Indexed runs: {count}; new embeddings: {total}")
        return int(not count)
    except Exception as exc:  # noqa: BLE001 — never log raw data or provider errors
        print(f"Indexing command failed: {type(exc).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
