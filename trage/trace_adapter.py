"""Allowlist-only adapter. No conversational text crosses this boundary."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal

import ijson
from pydantic import BaseModel, ConfigDict, Field, field_validator

TOOLS = frozenset(
    [
        "book_reservation",
        "calculate",
        "cancel_reservation",
        "get_flight_status",
        "get_reservation_details",
        "get_user_details",
        "list_all_airports",
        "search_direct_flight",
        "search_onestop_flight",
        "send_certificate",
        "transfer_to_human_agents",
        "update_reservation_baggages",
        "update_reservation_flights",
        "update_reservation_passengers",
        "other",
    ]
)
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    trace_id: Digest

    @field_validator("*", mode="after")
    @classmethod
    def normalize_datetime(cls, value):
        if isinstance(value, datetime):
            return (value if value.tzinfo else value.replace(tzinfo=UTC)).astimezone(
                UTC
            )
        return value


class Run(Record):
    type: Literal["run"] = "run"
    task_id: Digest
    source: Literal["gpt-4.1", "o4-mini"]
    started_at: datetime | None = None
    finished_at: datetime | None = None
    outcome: Literal["passed", "failed", "unknown"]


class Span(Record):
    type: Literal["span"] = "span"
    span_id: str = Field(pattern=r"^[0-9]{1,9}:[0-9]{1,4}$")
    sequence: int = Field(ge=0, le=999999999)
    started_at: datetime | None = None
    kind: Literal["assistant", "user", "tool_call", "tool_result", "other"]
    tool: str | None = None
    status: Literal["observed", "ok", "error"]

    @field_validator("tool")
    @classmethod
    def known_tool(cls, value):
        if value is not None and value not in TOOLS:
            raise ValueError("tool not allowlisted")
        return value


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def adapt_one(raw: dict, source: str) -> tuple[Run, list[Span]]:
    raw_id, task_id = raw["id"], raw["task_id"]
    if (
        not isinstance(raw_id, str)
        or not raw_id
        or not isinstance(task_id, (str, int))
        or isinstance(task_id, bool)
    ):
        raise ValueError("invalid identifiers")
    reward = (raw.get("reward_info") or {}).get("reward")
    outcome = (
        {0: "failed", 1: "passed"}.get(reward, "unknown")
        if not isinstance(reward, bool)
        else "unknown"
    )
    run = Run(
        trace_id=digest(f"{source}:{raw_id}"),
        task_id=digest(f"tau2-airline:{task_id}"),
        source=source,
        started_at=raw.get("start_time"),
        finished_at=raw.get("end_time"),
        outcome=outcome,
    )
    if run.started_at and run.finished_at and run.finished_at < run.started_at:
        raise ValueError("invalid time range")
    spans = []
    calls = {}
    for i, message in enumerate(raw["messages"]):
        role = message.get("role")
        timestamp = message.get("timestamp")

        def span(
            n,
            kind,
            status="observed",
            tool=None,
            *,
            i=i,
            timestamp=timestamp,
        ):
            return Span(
                trace_id=run.trace_id,
                span_id=f"{i}:{n}",
                sequence=i,
                started_at=timestamp,
                kind=kind,
                status=status,
                tool=tool,
            )

        if role == "tool":
            spans.append(
                span(
                    0,
                    "tool_result",
                    "error" if message.get("error") else "ok",
                    calls.get(message.get("id")),
                )
            )
        else:
            spans.append(span(0, role if role in ("assistant", "user") else "other"))
            if role == "assistant":
                for n, call in enumerate(message.get("tool_calls") or [], 1):
                    name = call.get("name")
                    name = name if name in TOOLS else "other"
                    if call.get("id") is not None:
                        calls[call["id"]] = name
                    spans.append(span(n, "tool_call", tool=name))
    return run, spans


def simulations(path: Path):
    with path.open("rb") as stream:
        yield from ijson.items(stream, "simulations.item")
