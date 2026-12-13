import json
from pathlib import Path

from trage.retrieval import diagnostic_hints, diverse_chunks, hints


def test_signal_and_alias_are_separate_constraints():
    tools, signal, _ = hints(
        "The agent searched for a flight with one connection and got no matches"
    )
    assert tools == ["search_onestop_flight"]
    assert signal == "empty_result"


def test_vietnamese_queries_separate_tool_retry_and_empty_result():
    tools, signal, _ = hints("Agent thử lại chuyến bay thẳng sau khi không có kết quả")
    assert tools == ["search_direct_flight"] and signal == "empty_result"
    assert diagnostic_hints("Agent thử lại vì công cụ báo lỗi") == (True, True, None)
    assert hints("Tra hồ sơ của hành khách")[0] == ["get_user_details"]
    assert hints("Sửa thông tin hành khách")[0] == ["update_reservation_passengers"]


def test_grounding_development_phrasings_resolve_to_one_intended_tool():
    path = Path(__file__).resolve().parents[1] / "benchmark" / "v1-keyword-dev.jsonl"
    for line in path.read_text().splitlines():
        case = json.loads(line)
        expected = [case["tool"]] if case["tool"] else []
        assert hints(case["question"])[0] == expected, case["question"]


def test_diagnostic_development_phrases_keep_the_tool_and_result_constraint():
    path = Path(__file__).resolve().parents[1] / "benchmark" / "v1-diagnostic-dev.jsonl"
    for line in path.read_text().splitlines():
        case = json.loads(line)
        tools, signal, _ = hints(case["question"])
        assert tools == [case["tool"]] and signal == case.get("signal"), case["id"]


def test_dedup_keeps_distinct_evidence_even_when_text_is_equal():
    first = {"trace_id": "a", "span_ids": ["1:0", "2:0"], "body": "tool failed"}
    nested_duplicate = {**first, "span_ids": ["2:0"]}
    distinct = {**first, "span_ids": ["3:0"]}
    different_run = {**first, "trace_id": "b"}
    assert diverse_chunks([first, nested_duplicate, distinct, different_run]) == [
        first,
        distinct,
        different_run,
    ]
