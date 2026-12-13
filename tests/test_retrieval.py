from trage.retrieval import diverse_chunks, hints


def test_signal_and_alias_are_separate_constraints():
    tools, signal, _ = hints(
        "The agent searched for a flight with one connection and got no matches"
    )
    assert tools == ["search_onestop_flight"]
    assert signal == "empty_result"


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
