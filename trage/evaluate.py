"""Run gold cases against a live tRAGe HTTP API. No provider credentials needed here."""

import argparse
import json
import math
import os
from collections import defaultdict
from pathlib import Path
from time import perf_counter

import httpx
from dotenv import load_dotenv


def evaluate(client, cases):
    groups = defaultdict(list)
    for case in cases:
        body = case["request"]
        modes = (
            ("keyword", "vector")
            if case.get("gold_spans")
            else (body.get("retrieval", "keyword"),)
        )
        for mode in modes:
            start = perf_counter()
            status = 0
            try:
                response = client.post("/query", json={**body, "retrieval": mode})
                status = response.status_code
                result = response.json() if response.is_success else {}
            except (httpx.HTTPError, ValueError):
                result = {}
            elapsed = (perf_counter() - start) * 1000
            gold = {tuple(item) for item in case.get("gold_spans", [])}
            evidence = result.get("evidence", [])[:5]
            found = {
                (item.get("trace_id"), span)
                for item in evidence
                for span in item.get("span_ids", [])
            }
            ids = {item.get("id") for item in evidence}
            claims = result.get("claims", [])
            groups[(case["family"], mode)].append(
                {
                    "id": case["id"],
                    "http_status": status,
                    "ms": round(elapsed, 2),
                    "correct": status == 200
                    and all(result.get(k) == v for k, v in case["expected"].items()),
                    "recall_at_5": len(found & gold) / len(gold) if gold else None,
                    "citation_ids_valid": all(
                        set(c["evidence_ids"]) <= ids for c in claims
                    )
                    if claims
                    else None,
                }
            )
    reports = []
    for (family, mode), rows in groups.items():
        times = sorted(row["ms"] for row in rows)
        recall = [row["recall_at_5"] for row in rows if row["recall_at_5"] is not None]
        reports.append(
            {
                "family": family,
                "mode": mode,
                "n": len(rows),
                "correctness": sum(row["correct"] for row in rows) / len(rows),
                "http_error_rate": sum(row["http_status"] != 200 for row in rows)
                / len(rows),
                "recall_at_5": sum(recall) / len(recall) if recall else None,
                "p50_ms": times[math.ceil(0.5 * len(times)) - 1],
                "p95_ms": times[math.ceil(0.95 * len(times)) - 1],
                "cases": rows,
            }
        )
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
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
        report = evaluate(client, cases)
    print(json.dumps(report, indent=2))
    return int(any(group["http_error_rate"] for group in report))


if __name__ == "__main__":
    raise SystemExit(main())
