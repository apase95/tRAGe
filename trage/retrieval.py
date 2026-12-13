"""Keyword hints for the allowlisted Airline trace vocabulary."""

import re

from trage.trace_adapter import ERROR_CODES

ALIASES = {
    "book_reservation": r"(?:create|make|new)\b.{0,24}\b(?:book(?:ing)?|reservation)|book a flight",
    "calculate": r"\b(?:calculat\w*|comput\w*|arithmetic|numerical amount)\b",
    "cancel_reservation": r"\b(?:cancel\w*|void)\b.{0,32}\b(?:booking|reservation|flight)\b",
    "get_flight_status": r"\b(?:flight status|on schedule|departure status|flight delay\w*)\b",
    "get_reservation_details": r"\b(?:booking details|reservation details|details of an existing booking)\b",
    "get_user_details": r"\b(?:(?:traveler|traveller|customer|user) profile|customer details)\b",
    "list_all_airports": r"\b(?:list|which|all)\b.{0,35}\bairports\b",
    "search_direct_flight": r"\b(?:nonstop|non.stop|direct)\s+flight\b|\bwithout (?:a )?(?:stop|connection)\b",
    "search_onestop_flight": r"\b(?:one.stop|one connection|single (?:stop|layover|connection)|connecting flight)\b",
    "send_certificate": r"\b(?:voucher|compensation certificate|travel credit)\b",
    "transfer_to_human_agents": r"\b(?:human (?:agent|representative)|escalat\w* to (?:staff|support))\b",
    "update_reservation_baggages": r"\b(?:change|update|add|remove)\b.{0,28}\b(?:baggage|luggage|bags?)\b",
    "update_reservation_flights": r"\b(?:change|update|modify)\b.{0,28}\b(?:itinerary|flight dates?|flight booking)\b|\brebook\w*\b",
    "update_reservation_passengers": r"\b(?:change|update|correct)\b.{0,28}\b(?:passenger details|passenger names?|traveler names?)\b",
}
STOP = frozenset(
    {
        "a",
        "an",
        "and",
        "agent",
        "did",
        "find",
        "for",
        "in",
        "me",
        "of",
        "run",
        "show",
        "that",
        "the",
        "to",
        "tried",
        "was",
        "where",
        "which",
        "with",
    }
)


def hints(question):
    text = question.casefold()
    tools = [
        tool
        for tool, pattern in ALIASES.items()
        if re.search(rf"\b{tool}\b|{pattern}", text)
    ]
    signal = None
    for value, pattern in (
        (
            "empty_result",
            r"\b(?:empty_result|empty results?|nothing found|no (?:matches|results))\b",
        ),
        ("timeout", r"\b(?:timeout|timed out|deadline exceeded)\b"),
    ):
        if re.search(pattern, text):
            signal = value
            break
    words = list(
        dict.fromkeys(
            word
            for word in re.findall(r"[^\W_]+", text)
            if len(word) > 1 and word not in STOP
        )
    )[:16]
    return tools, signal, words


def diagnostic_hints(question):
    text = question.casefold()
    retry = bool(
        re.search(
            r"\b(?:retr(?:y|ies|ied)|repeat(?:ed|s)?|tried again)\b|thử lại|gọi lại",
            text,
        )
    )
    error = bool(
        re.search(
            r"\b(?:errors?|errored|tool failure|tool failed)\b|lỗi tool|công cụ lỗi",
            text,
        )
    )
    code = next(
        (
            item
            for item in sorted(ERROR_CODES)
            if re.search(rf"\b{item.casefold()}\b", text)
        ),
        None,
    )
    return retry, error, code


def diverse_chunks(rows, limit=5):
    """Skip chunks covering no new evidence; retain equal text from distinct spans."""
    spans = set()
    selected = []
    for row in rows:
        ids = {(row["trace_id"], span) for span in row["span_ids"]}
        if not (ids - spans):
            continue
        selected.append(row)
        spans.update(ids)
        if len(selected) == limit:
            break
    return selected
