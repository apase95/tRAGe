"""Build the v1 keyword/SQL cases against the full Airline corpus metadata."""

import argparse
import json
import os
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

import httpx
from dotenv import load_dotenv

from trage.evaluate import evaluate, percentile
from trage.trace_adapter import adapt_one, simulations

PAGE_SIZE = 25
PAGE_BUDGET = 5
LIST_FILTERS = (
    ("all-tool-errors", {"status": "error"}),
    ("all-empty-results", {"signal": "empty_result"}),
    ("seat-errors", {"error_code": "INSUFFICIENT_SEATS"}),
    ("retries-after-empty", {"retry_after": "empty_result"}),
    ("timeouts", {"signal": "timeout"}),
    ("all-direct-flight-spans", {"tool": "search_direct_flight"}),
)


def corpus(path):
    for source in ("gpt-4.1", "o4-mini"):
        for record in simulations(path / f"{source}.json"):
            run, spans = adapt_one(record, source)
            if run.finished_at:
                yield run, spans


def cases_for(records, manifest):
    runs = sorted((run for run, _ in records), key=lambda run: run.trace_id)
    counts = Counter(run.outcome for run in runs)
    by_task = defaultdict(list)
    for run in runs:
        by_task[run.task_id].append(run)
    cases = []

    def add(identifier, family, question, route, expected=None, **body):
        case = {
            "id": identifier,
            "family": family,
            "request": {"question": question, **body},
            "expected": {"status": "ok", "route": route, **(expected or {})},
        }
        cases.append(case)
        return case

    for intent in manifest:
        if "reason" in intent:
            add(
                intent["id"],
                "reviewed_abstention",
                intent["question"],
                "similar",
                expected={
                    "status": "insufficient_evidence",
                    "reason": intent["reason"],
                },
            )
            continue
        gold = sorted(
            (run.trace_id, span.span_id)
            for run, spans in records
            if run.outcome == intent["outcome"]
            for span in spans
            if span.kind == "tool_result"
            and span.tool == intent["tool"]
            and (not intent.get("signal") or span.result_signal == intent["signal"])
        )
        if not gold:
            raise ValueError(
                f"Missing reference spans for {intent['id']}; do not silently drop cases"
            )
        add(
            intent["id"],
            "semantic",
            intent["question"],
            "similar",
            outcome=intent["outcome"],
        )["gold_spans"] = gold
    for i, run in enumerate(runs[:: max(1, len(runs) // 10)][:10]):
        add(
            f"lookup-{i}",
            "lookup",
            "Open this trace",
            "lookup",
            trace_id=run.trace_id,
            expected={"run": {"trace_id": run.trace_id, "outcome": run.outcome}},
        )
    for i, group in enumerate(list(by_task.values())[:5]):
        first = group[0]
        other = next(run for run in group if run.source != first.source)
        add(
            f"compare-{i}",
            "compare",
            "Compare versions",
            "compare",
            trace_id=first.trace_id,
            expected={
                "runs": [
                    {"trace_id": x.trace_id, "outcome": x.outcome}
                    for x in (first, other)
                ]
            },
        )
    for i, (question, outcome) in enumerate(
        (
            ("Count runs", None),
            ("Count passed runs", "passed"),
            ("Count failed runs", "failed"),
            ("Count unknown runs", "unknown"),
            ("Có bao nhiêu lần chạy thất bại?", "failed"),
        )
    ):
        add(
            f"count-{i}",
            "count",
            question,
            "count",
            expected={
                "count": counts[outcome] if outcome else len(runs),
                "outcome": outcome,
            },
        )
    for i, question in enumerate(
        (
            "How many runs timed out last week?",
            "Count tool calls",
            "Count runs today",
            "How many users?",
            "Count runs in January",
        )
    ):
        add(
            f"abstain-{i}",
            "abstention",
            question,
            "count",
            expected={
                "status": "insufficient_evidence",
                "reason": "unsupported_count_scope",
            },
        )
    for i, trace in enumerate(("a" * 64, "b" * 64, "c" * 64), 5):
        add(
            f"abstain-{i}",
            "abstention",
            "Open this trace",
            "lookup",
            trace_id=trace,
            expected={"status": "insufficient_evidence", "reason": "trace_not_found"},
        )
    for i, (q, route) in enumerate(
        (("Open that run", "lookup"), ("Compare versions", "compare")), 8
    ):
        add(
            f"abstain-{i}",
            "abstention",
            q,
            route,
            expected={
                "status": "insufficient_evidence",
                "reason": "missing_trace_reference",
            },
        )
    return cases


def listing_gold(records, filters):
    return {
        (run.trace_id, s.span_id)
        for run, spans in records
        for s in spans
        if s.kind in ("tool_call", "tool_result")
        and ("retry_after" not in filters or s.kind == "tool_call")
        and all(
            getattr(s, "result_signal" if k == "signal" else k) == v
            for k, v in filters.items()
        )
    }


def measure_listing(client, records, *, page_size=PAGE_SIZE, page_budget=PAGE_BUDGET):
    results = []
    for name, filters in LIST_FILTERS:
        expected = listing_gold(records, filters)
        received = set()
        duplicates = 0
        offset = 0
        times = []
        for _ in range(page_budget):
            begin = perf_counter()
            response = client.post(
                "/query",
                json={
                    "question": "List evidence",
                    "listing": {**filters, "offset": offset, "limit": page_size},
                },
            )
            times.append((perf_counter() - begin) * 1000)
            response.raise_for_status()
            body = response.json()
            if (
                body["route"] != "list"
                or body["timings_ms"]["embedding_ms"]
                or body["timings_ms"]["generation_ms"]
            ):
                raise ValueError("listing did not use standalone SQL")
            for item in body["evidence"]:
                ref = (item["trace_id"], item["span_id"])
                duplicates += ref in received
                received.add(ref)
            offset = body["page"]["next_offset"]
            if offset is None:
                break
        results.append(
            {
                "id": name,
                "gold": len(expected),
                "seen": len(received),
                "pages": len(times),
                "end": offset is None,
                "recall": len(received & expected) / len(expected)
                if expected
                else None,
                "false_positives": len(received - expected),
                "complete_and_exact": offset is None
                and received == expected
                and duplicates == 0,
                "duplicates": duplicates,
                "p95_page_ms": round(percentile(times, 0.95), 2),
            }
        )
    return results


def gates(fast):
    semantic = [row for row in fast if row["family"] == "semantic"]
    counts = [row for row in fast if row["family"] == "count"]
    structured = [
        row for row in fast if row["family"] in {"lookup", "compare", "abstention"}
    ]
    return {
        "find_hit_at_5_ge_90_percent": bool(semantic)
        and all(row["hit_at_5"] >= 0.90 for row in semantic),
        "counts_exact": bool(counts)
        and all(row["correctness"] == 1.0 for row in counts),
        "structured_cases_exact": bool(structured)
        and all(row["correctness"] == 1.0 for row in structured),
        "fast_p95_le_5s_without_http_errors": bool(fast)
        and all(row["p95_ms"] <= 5000 and not row["http_error_rate"] for row in fast),
    }


def measure(client, records, manifest_path, *, audit=False):
    manifest = [
        json.loads(line)
        for line in Path(manifest_path).read_text().splitlines()
        if line.strip()
    ]
    cases = cases_for(records, manifest)
    fast = evaluate(client, cases, concurrency=5, semantic_modes=("keyword",))
    listing = measure_listing(client, records)
    result = {
        "cases": cases,
        "fast": fast,
        "list": listing,
        "gates": gates(fast),
    }
    reviewed = [row for row in fast if row["family"] == "reviewed_abstention"]
    if reviewed:
        result["gates"]["reviewed_abstention_exact"] = all(
            row["correctness"] == 1.0 for row in reviewed
        )
    if audit:
        result["audit"] = measure_listing(
            client, records, page_size=100, page_budget=20
        )
        result["gates"]["audit_complete_and_exact"] = all(
            row["complete_and_exact"] for row in result["audit"]
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--corpus", type=Path, default=Path("data/tau2-airline"))
    parser.add_argument(
        "--manifest", type=Path, default=Path("benchmark/v1-intents.jsonl")
    )
    parser.add_argument(
        "--unknown",
        type=Path,
        help="extra keyword abstention cases, reported separately",
    )
    parser.add_argument(
        "--audit",
        action="store_true",
        help="check exact listing matches up to 20 pages of 100 spans",
    )
    parser.add_argument(
        "--require-pass",
        action="store_true",
        help="fail if any reviewed v1 gate fails; requires --audit",
    )
    args = parser.parse_args()
    if args.require_pass and not args.audit:
        parser.error("--require-pass requires --audit")
    load_dotenv()
    token = os.getenv("TRAGE_QUERY_TOKEN")
    if not token:
        parser.error("TRAGE_QUERY_TOKEN required")
    with httpx.Client(
        base_url=args.url, headers={"Authorization": f"Bearer {token}"}, timeout=30
    ) as client:
        result = measure(
            client, list(corpus(args.corpus)), args.manifest, audit=args.audit
        )
        if args.unknown:
            cases = [
                json.loads(line)
                for line in args.unknown.read_text().splitlines()
                if line.strip()
            ]
            result["unknown"] = evaluate(
                client, cases, concurrency=5, semantic_modes=("keyword",)
            )
    print(json.dumps(result, indent=2))
    if args.require_pass:
        required = result["gates"]
        return int(
            not required.get("reviewed_abstention_exact") or not all(required.values())
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
