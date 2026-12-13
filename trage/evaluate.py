"""Evaluate labeled cases over HTTP with configurable concurrency."""

import argparse
import json
import math
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

import httpx
from dotenv import load_dotenv


def percentile(values, rank):
    return sorted(values)[math.ceil(rank * len(values)) - 1] if values else None


def matches(actual, expected):
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            key in actual and matches(actual[key], value)
            for key, value in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(matches(a, e) for a, e in zip(actual, expected, strict=True))
        )
    return actual == expected


def measure(client, case, mode):
    start = perf_counter()
    status = 0
    try:
        response = client.post("/query", json={**case["request"], "retrieval": mode})
        status = response.status_code
        result = response.json() if response.is_success else {}
    except (httpx.HTTPError, ValueError):
        result = {}
    elapsed = (perf_counter() - start) * 1000
    gold = {tuple(item) for item in case.get("gold_spans", [])}
    evidence = result.get("evidence", [])[:5]
    hits = [
        {(item.get("trace_id"), span) for span in item.get("span_ids", [])}
        for item in evidence
    ]
    found = set().union(*hits)
    first_rank = next((rank for rank, item in enumerate(hits, 1) if item & gold), None)
    ids = {item.get("id") for item in evidence}
    claims = result.get("claims", [])
    return {
        "id": case["id"],
        "http_status": status,
        "ms": round(elapsed, 2),
        "correct": status == 200 and matches(result, case["expected"]),
        "hit_at_5": bool(gold & found) if gold else None,
        "rr_at_5": ((1 / first_rank) if first_rank else 0.0) if gold else None,
        "recall_at_5": len(found & gold) / len(gold) if gold else None,
        "citation_ids_valid": all(set(c["evidence_ids"]) <= ids for c in claims)
        if claims
        else None,
        "timings_ms": result.get("timings_ms", {}),
    }


def evaluate(client, cases, concurrency=1, *, semantic_modes=("keyword", "vector")):
    groups = defaultdict(list)
    work = [
        (case, mode)
        for case in cases
        for mode in (
            semantic_modes
            if case.get("gold_spans")
            else (case["request"].get("retrieval", "keyword"),)
        )
    ]
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        for (case, mode), row in zip(
            work, pool.map(lambda job: measure(client, *job), work), strict=True
        ):
            groups[(case["family"], mode)].append(row)
    reports = []
    for (family, mode), rows in groups.items():
        times = [r["ms"] for r in rows]
        recall = [r["recall_at_5"] for r in rows if r["recall_at_5"] is not None]
        reports.append(
            {
                "family": family,
                "mode": mode,
                "n": len(rows),
                "concurrency": concurrency,
                "correctness": sum(r["correct"] for r in rows) / len(rows),
                "http_error_rate": sum(r["http_status"] != 200 for r in rows)
                / len(rows),
                "recall_at_5": sum(recall) / len(recall) if recall else None,
                "hit_at_5": sum(value > 0 for value in recall) / len(recall)
                if recall
                else None,
                "mrr_at_5": sum(r["rr_at_5"] for r in rows if r["rr_at_5"] is not None)
                / len(recall)
                if recall
                else None,
                "p50_ms": percentile(times, 0.5),
                "p95_ms": percentile(times, 0.95),
                "stage_p95_ms": {
                    key: percentile(
                        [r["timings_ms"][key] for r in rows if key in r["timings_ms"]],
                        0.95,
                    )
                    for key in ("embedding_ms", "generation_ms", "db_and_local_ms")
                },
                "cases": rows,
            }
        )
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--concurrency", type=int, default=1)
    args = parser.parse_args()
    if not 1 <= args.concurrency <= 30:
        parser.error("concurrency must be between 1 and 30")
    load_dotenv()
    token = os.environ.get("TRAGE_QUERY_TOKEN")
    if not token:
        parser.error("TRAGE_QUERY_TOKEN required")
    cases = [
        json.loads(line) for line in args.cases.read_text().splitlines() if line.strip()
    ]
    if not cases:
        parser.error("at least one case required")
    with httpx.Client(
        base_url=args.url, headers={"Authorization": f"Bearer {token}"}, timeout=40
    ) as client:
        report = evaluate(client, cases, concurrency=args.concurrency)
    print(json.dumps(report, indent=2))
    return int(any(group["http_error_rate"] for group in report))


if __name__ == "__main__":
    raise SystemExit(main())
