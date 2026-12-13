"""Allowlist-only adapter. No conversational text crosses this boundary."""

import hashlib
import json
import re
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
    result_signal: Literal["unknown", "empty_result", "timeout"] = "unknown"
    error_code: (
        Literal[
            "TIMEOUT",
            "ETIMEDOUT",
            "DEADLINE_EXCEEDED",
            "RATE_LIMITED",
            "INVALID_ARGUMENT",
            "INSUFFICIENT_SEATS",
            "INSUFFICIENT_BALANCE",
            "NOT_FOUND",
        ]
        | None
    ) = None
    retry_count: int | None = Field(default=None, ge=0, le=9999)
    retry_after: Literal["empty_result", "error", "timeout"] | None = None

    @field_validator("tool")
    @classmethod
    def known_tool(cls, value):
        if value is not None and value not in TOOLS:
            raise ValueError("tool not allowlisted")
        return value


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


ERROR_CODES = {
    "TIMEOUT",
    "ETIMEDOUT",
    "DEADLINE_EXCEEDED",
    "RATE_LIMITED",
    "INVALID_ARGUMENT",
    "INSUFFICIENT_SEATS",
    "INSUFFICIENT_BALANCE",
    "NOT_FOUND",
}
TEXT_ERROR_CODES = {
    "INSUFFICIENT_SEATS": r"^(?:error:\s*)?not enough seats\b",
    "INSUFFICIENT_BALANCE": r"^(?:error:\s*)?(?:gift card balance is not enough|insufficient (?:gift card )?balance)\b",
    "NOT_FOUND": r"^(?:error:\s*)?(?:user|reservation|flight)\s+[^\n]{1,120}\s+not found[.!]?\s*$",
}


def tool_signal(message):
    raw_content = message.get("content")
    content = raw_content
    if isinstance(content, str) and len(content) <= 8192:
        try:
            content = json.loads(content)
        except ValueError:
            content = None
    if message.get("error") is True:
        code = message.get("error_code") or (
            content.get("code") if isinstance(content, dict) else None
        )
        if not isinstance(code, str) or code not in ERROR_CODES:
            text = (
                raw_content
                if isinstance(raw_content, str) and len(raw_content) <= 8192
                else ""
            )
            code = next(
                (
                    key
                    for key, pattern in TEXT_ERROR_CODES.items()
                    if re.search(pattern, text.strip(), re.IGNORECASE)
                ),
                None,
            )
        return (
            "timeout"
            if code in {"TIMEOUT", "ETIMEDOUT", "DEADLINE_EXCEEDED"}
            else "unknown"
        ), code
    if message.get("error") is False and (
        content == []
        or (
            isinstance(content, dict)
            and len(content) == 1
            and any(content.get(key) == [] for key in ("results", "flights"))
        )
    ):
        return "empty_result", None
    return "unknown", None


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
    failed_attempts = {}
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
            **signals,
        ):
            return Span(
                trace_id=run.trace_id,
                span_id=f"{i}:{n}",
                sequence=i,
                started_at=timestamp,
                kind=kind,
                status=status,
                tool=tool,
                **signals,
            )

        if role == "tool":
            name, fingerprint, retries, retry_after = calls.pop(
                message.get("id"), (None, None, None, None)
            )
            signal, code = tool_signal(message)
            errored = message.get("error") is True
            if fingerprint is not None and (errored or signal == "empty_result"):
                failed_attempts[fingerprint] = (
                    retries,
                    signal if signal != "unknown" else "error",
                )
            spans.append(
                span(
                    0,
                    "tool_result",
                    "error"
                    if errored
                    else "ok"
                    if message.get("error") is False
                    else "observed",
                    name,
                    result_signal=signal,
                    error_code=code,
                    retry_count=retries,
                    retry_after=retry_after,
                )
            )
        else:
            spans.append(span(0, role if role in ("assistant", "user") else "other"))
            if role == "assistant":
                for n, call in enumerate(message.get("tool_calls") or [], 1):
                    name = call.get("name")
                    name = name if name in TOOLS else "other"
                    args = call.get("arguments")
                    fingerprint = None
                    retries = retry_after = None
                    if (
                        name != "other"
                        and isinstance(args, dict)
                        and call.get("id") is not None
                    ):
                        # Compare in memory only. Neither arguments nor their fingerprints leave the adapter.
                        fingerprint = (
                            name,
                            json.dumps(args, sort_keys=True, default=str),
                        )
                        previous_count, retry_after = failed_attempts.pop(
                            fingerprint, (-1, None)
                        )
                        retries = previous_count + 1
                    if call.get("id") is not None:
                        calls[call["id"]] = (name, fingerprint, retries, retry_after)
                    spans.append(
                        span(
                            n,
                            "tool_call",
                            tool=name,
                            retry_count=retries,
                            retry_after=retry_after,
                        )
                    )
    return run, spans


def simulations(path: Path):
    with path.open("rb") as stream:
        yield from ijson.items(stream, "simulations.item")
