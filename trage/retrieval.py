"""Keyword hints for the allowlisted Airline trace vocabulary."""

import re
import unicodedata

from trage.trace_adapter import ERROR_CODES

ALIASES = {
    "book_reservation": r"\b(?:creat\w*|mak(?:e|es|ing)|made|new)\b.{0,24}\b(?:booking|reservation)\b|\bbook(?:ed|ing)? (?:a|the) flight\b",
    "calculate": r"\b(?:calculat\w*|comput\w*|arithmetic|numerical amount)\b",
    "cancel_reservation": r"\b(?:cancel\w*|void\w*)\b.{0,32}\b(?:booking|reservation|flight)\b",
    "get_flight_status": r"\b(?:flight(?:['’]s)?\s+(?:operational\s+)?status|operational status of (?:a |the )?flight|on schedule|departure status|flight delay\w*)\b",
    "get_reservation_details": r"\b(?:booking details|reservation details|details of an existing booking|(?:pull|open|retrieve|inspect)\w*\b.{0,20}\b(?:existing booking|reservation record))\b",
    "get_user_details": r"\b(?:(?:traveler|traveller|customer|user) profile|customer details)\b",
    "list_all_airports": r"\b(?:list|which|all)\b.{0,35}\bairports\b",
    "search_direct_flight": r"\b(?:nonstop|non.stop|direct)\s+flight\b|\bwithout (?:a )?(?:stop|connection)\b",
    "search_onestop_flight": r"\b(?:one.stop|one connection|single (?:stop|layover|connection)|connecting flight)\b",
    "send_certificate": r"\b(?:voucher|compensation certificate|travel credit|certificate[- ]issuing|issu(?:e|es|ed|ing) (?:a |the )?certificate|certificate (?:was |is )?issued)\b",
    "transfer_to_human_agents": r"\b(?:human (?:agent|representative)|escalat\w* to (?:staff|support))\b",
    "update_reservation_baggages": r"\b(?:change|update|add|remove)\b.{0,28}\b(?:baggage|luggage|bags?)\b",
    "update_reservation_flights": r"\b(?:change|update|modify)\b.{0,28}\b(?:itinerary|flight dates?|flight booking)\b|\brebook\w*\b",
    "update_reservation_passengers": r"\b(?:chang\w*|updat\w*|correct\w*|amend\w*|fix\w*)\b.{0,28}\b(?:passenger details|passenger names?|travell?er names?)\b",
}
VI_ALIASES = {
    "book_reservation": r"\b(?:tao (?:ve|dat cho|don dat cho)|dat ve moi|dat cho moi|dat ve may bay)\b",
    "calculate": r"\b(?:tinh toan|phep tinh|tinh\s+(?:chenh lech|so tien|phi|tong tien))\b",
    "cancel_reservation": r"\b(?:huy|bo)\b.{0,16}\b(?:dat cho|ve|ma dat cho)\b",
    "get_flight_status": r"\b(?:trang thai|tinh trang|kiem tra gio)\b.{0,18}\bchuyen bay\b|\bchuyen bay\b.{0,20}\b(?:tre|dung gio)\b",
    "get_reservation_details": r"\b(?:chi tiet|thong tin|ho so)\b.{0,18}\b(?:dat cho|ve da dat)\b|\btra\b.{0,14}\bma dat cho\b",
    "get_user_details": r"\b(?:ho so|(?:tra|xem|lay|kiem tra)\b.{0,12}\bthong tin)\b.{0,18}\b(?:hanh khach|khach hang|nguoi dung)\b",
    "list_all_airports": r"\b(?:liet ke|danh sach|tat ca|nhung)\b.{0,20}\bsan bay\b",
    "search_direct_flight": r"\b(?:chuyen bay thang|bay thang|bay khong dung|khong qua canh|khong diem dung|khong noi chuyen)\b",
    "search_onestop_flight": r"\b(?:mot diem dung|mot lan qua canh|mot chang noi chuyen|qua canh mot lan|noi chuyen mot lan)\b",
    "send_certificate": r"\b(?:phieu boi thuong|phieu qua tang|ma boi thuong|phat hanh chung nhan|voucher)\b",
    "transfer_to_human_agents": r"\b(?:chuyen|noi may|noi chuyen)\b.{0,26}\b(?:nhan vien|tong dai|nguoi ho tro)\b",
    "update_reservation_baggages": r"\b(?:doi|sua|them|bot|cap nhat)\b.{0,18}\b(?:hanh ly|kien ky gui|kien do)\b",
    "update_reservation_flights": r"\b(?:doi|sua|cap nhat)\b.{0,18}\b(?:lich trinh|lich bay|ngay bay|chuyen bay)\b",
    "update_reservation_passengers": r"\b(?:doi|sua|cap nhat|chinh sua)\b.{0,18}\b(?:ten hanh khach|thong tin hanh khach|ten nguoi bay)\b",
}
# Two nearby anchors support inflection and passive/reversed phrasing without broad OR matching.
PAIR_ALIASES = {
    "get_reservation_details": (
        r"inspect\w*|retriev\w*|look\w* up|open\w*",
        r"(?:booking details|reservation record|(?:booking|reservation) (?:already )?on file)",
    ),
    "cancel_reservation": (r"cancel\w*|void\w*", r"(?:booking|reservation|flight)"),
    "update_reservation_flights": (
        r"chang\w*|updat\w*|modif\w*|amend\w*",
        r"(?:itinerary|flight dates?|ngay bay|lich trinh)",
    ),
    "update_reservation_baggages": (
        r"chang\w*|updat\w*|add\w*|remov\w*|them|bot|doi",
        r"(?:baggage|luggage|bags?|hanh ly|kien ky gui)",
    ),
    "update_reservation_passengers": (
        r"correct\w*|fix\w*|amend\w*|sua ten|doi ten",
        r"(?:passenger names?|travell?er names?|nguoi dung tren ve|nguoi tren ve)",
    ),
    "transfer_to_human_agents": (
        r"transfer\w*|rout\w*|hand(?:ed|ing)? (?:off|over)|turn(?:ed|ing)? [\w ]{0,24}over|noi may|ban giao|chuyen may",
        r"(?:operator|human (?:agent|representative)|tong dai|nhan vien)",
    ),
}


def paired_intent(text, tool):
    if tool not in PAIR_ALIASES:
        return False
    action, item = PAIR_ALIASES[tool]
    return bool(
        re.search(
            rf"\b(?:{action})\b.{{0,40}}\b(?:{item})\b|\b(?:{item})\b.{{0,40}}\b(?:{action})\b",
            text,
        )
    )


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


def fold(text):
    folded = unicodedata.normalize("NFKD", text.casefold()).replace("đ", "d")
    return "".join(char for char in folded if not unicodedata.combining(char))


def hints(question):
    text = question.casefold()
    folded = fold(text)
    tools = [
        tool
        for tool, pattern in ALIASES.items()
        if re.search(rf"\b{tool}\b|{pattern}", text)
        or re.search(VI_ALIASES[tool], folded)
        or paired_intent(folded, tool)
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
    if signal is None:
        if re.search(
            r"\b(?:khong co ket qua|khong tra ve ket qua|khong ra ket qua|tra ve rong|ket qua (?:duoc )?(?:tra (?:ve )?)?rong)\b",
            folded,
        ):
            signal = "empty_result"
        elif re.search(
            r"\b(?:het thoi gian|qua thoi gian|qua han cho|qua han phan hoi)\b", folded
        ):
            signal = "timeout"
    words = list(
        dict.fromkeys(
            word
            for word in re.findall(r"[^\W_]+", text)
            if len(word) > 1 and word not in STOP
        )
    )[:16]
    return tools, signal, words


def diagnostic_hints(question):
    text = fold(question)
    retry = bool(
        re.search(
            r"\b(?:retr(?:y|ies|ied)|repeat(?:ed|s)?|tried again)\b|\b(?:thu lai|goi lai|lap lai)\b",
            text,
        )
    )
    error = bool(
        re.search(
            r"\b(?:errors?|errored|tool failure|tool failed)\b|\b(?:loi tool|loi cong cu|cong cu loi|cong cu bao loi)\b",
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
