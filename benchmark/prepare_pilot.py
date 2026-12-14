"""Derive a frozen pilot from source metadata, without reading retrieval results."""

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from trage.trace_adapter import adapt_one, simulations

DESCRIPTIONS = {
    "book_reservation": "create a flight booking",
    "calculate": "compute a numerical amount",
    "cancel_reservation": "cancel an existing booking",
    "get_flight_status": "verify whether a flight was on schedule",
    "get_reservation_details": "look up the details of an existing booking",
    "get_user_details": "look up the traveler profile",
    "list_all_airports": "list the airports the airline operates at",
    "search_direct_flight": "look for a nonstop flight",
    "search_onestop_flight": "look for a flight with one connection",
    "send_certificate": "issue a compensation voucher",
    "transfer_to_human_agents": "hand the request to a human representative",
    "update_reservation_baggages": "change the baggage on a booking",
    "update_reservation_flights": "change the itinerary on a booking",
    "update_reservation_passengers": "change passenger details on a booking",
}


def sample(corpus, *, holdout=False):
    groups = defaultdict(dict)
    for source in ("gpt-4.1", "o4-mini"):
        for raw in simulations(corpus / f"{source}.json"):
            run, spans = adapt_one(raw, source)
            if run.finished_at:
                groups[run.task_id].setdefault(source, (run, spans))
    paired = sorted(task for task, runs in groups.items() if len(runs) == 2)
    random.Random(1701).shuffle(paired)
    if len(paired) < 32:
        raise ValueError("not enough paired tasks")
    if holdout and len(paired) < 44:
        raise ValueError("not enough held-out tasks")
    paired_tasks, single_tasks = (
        (paired[32:42], paired[42:]) if holdout else (paired[:16], paired[16:32])
    )
    selected = [item for task in paired_tasks for item in groups[task].values()]
    selected.extend(
        groups[task][("gpt-4.1", "o4-mini")[i % 2]]
        for i, task in enumerate(single_tasks)
    )
    return selected


def labels(selected, *, holdout=False):
    cases = []
    groups = defaultdict(list)

    def add(
        identifier,
        family,
        question,
        route,
        status="ok",
        *,
        expected=None,
        gold=None,
        **kwargs,
    ):
        case = {
            "id": identifier,
            "family": family,
            "request": {"question": question, **kwargs},
            "expected": {"route": route, "status": status, **(expected or {})},
        }
        if gold:
            case["gold_spans"] = gold
        cases.append(case)

    for run, spans in selected:
        for span in spans:
            if span.kind != "tool_result" or span.tool not in DESCRIPTIONS:
                continue
            groups[(span.tool, run.outcome, "any")].append((run.trace_id, span.span_id))
            if span.result_signal == "empty_result":
                groups[(span.tool, run.outcome, "empty")].append(
                    (run.trace_id, span.span_id)
                )
    ordered = sorted(groups, key=lambda key: (len(groups[key]), key))
    if len(ordered) < (1 if holdout else 20):
        raise ValueError("not enough semantic concepts")
    for i, (tool, outcome, signal) in enumerate(ordered[:20], 1):
        ending = " and got no matches" if signal == "empty" else ""
        add(
            f"semantic-{i:02}",
            "semantic",
            f"Find a run where the agent tried to {DESCRIPTIONS[tool]}{ending}.",
            "similar",
            gold=sorted(groups[tool, outcome, signal]),
            outcome=outcome,
        )
    for i, (run, _) in enumerate(selected[::4][:10], 1):
        add(
            f"lookup-{i:02}",
            "lookup",
            "Open this run",
            "lookup",
            trace_id=run.trace_id,
            expected={"run": {"trace_id": run.trace_id, "outcome": run.outcome}},
        )
    for i in range(5):
        old, new = (item[0] for item in selected[2 * i : 2 * i + 2])
        add(
            f"compare-{i + 1:02}",
            "compare",
            "Compare agent versions",
            "compare",
            trace_id=old.trace_id,
            expected={
                "runs": [
                    {"trace_id": old.trace_id, "outcome": old.outcome},
                    {"trace_id": new.trace_id, "outcome": new.outcome},
                ]
            },
        )
    counts = Counter(run.outcome for run, _ in selected)
    for i, (question, outcome) in enumerate(
        [
            ("Count runs", None),
            ("Count failed runs", "failed"),
            ("Count passed runs", "passed"),
            ("Count unknown runs", "unknown"),
            ("Có bao nhiêu lần chạy thất bại?", "failed"),
        ],
        1,
    ):
        add(
            f"count-{i:02}",
            "count",
            question,
            "count",
            expected={
                "count": counts[outcome] if outcome else len(selected),
                "outcome": outcome,
            },
        )
    for i, question in enumerate(
        [
            "How many runs timed out last week?",
            "How many users?",
            "Count runs today",
            "How many tool calls?",
            "Count runs in January",
        ],
        1,
    ):
        add(
            f"abstain-{i:02}",
            "abstention",
            question,
            "count",
            "insufficient_evidence",
            expected={"reason": "unsupported_count_scope"},
        )
    for i, false_id in enumerate(("a" * 64, "b" * 64, "c" * 64), 6):
        add(
            f"abstain-{i:02}",
            "abstention",
            "Open this run",
            "lookup",
            "insufficient_evidence",
            trace_id=false_id,
            expected={"reason": "trace_not_found"},
        )
    for i, (run, _) in enumerate(selected[-2:], 9):
        add(
            f"abstain-{i:02}",
            "abstention",
            "Compare versions",
            "compare",
            "insufficient_evidence",
            trace_id=run.trace_id,
            expected={"reason": "no_comparable_run"},
        )
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--corpus", type=Path, default=Path("data/tau2-airline"))
    parser.add_argument("--holdout", action="store_true")
    args = parser.parse_args()
    chosen = sample(args.corpus, holdout=args.holdout)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "traces.jsonl").open("w") as file:
        for run, spans in chosen:
            for record in [run, *spans]:
                print(record.model_dump_json(), file=file)
    with (args.output / "cases.jsonl").open("w") as file:
        for case in labels(chosen, holdout=args.holdout):
            print(json.dumps(case, ensure_ascii=False), file=file)


if __name__ == "__main__":
    main()
