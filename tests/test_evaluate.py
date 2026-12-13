import httpx

from trage.evaluate import evaluate, matches, passes


def test_nested_expectations_reject_wrong_trace_or_run_order():
    actual = {"runs": [{"trace_id": "a", "outcome": "passed"}, {"trace_id": "b"}]}
    assert matches(actual, {"runs": [{"trace_id": "a"}, {"trace_id": "b"}]})
    assert not matches(actual, {"runs": [{"trace_id": "b"}, {"trace_id": "a"}]})
    assert not matches(actual, {"missing": None})


def test_recall_and_rank_are_independent_of_success_status():
    def respond(request):
        assert request.url.path == "/query"
        evidence = [
            {"trace_id": "irrelevant", "span_ids": ["0:0"]},
            {"trace_id": "target", "span_ids": ["1:0"]},
        ]
        return httpx.Response(200, json={"status": "ok", "evidence": evidence})

    cases = [
        {
            "id": "fixture",
            "family": "semantic",
            "request": {"question": "example"},
            "expected": {"status": "ok"},
            "gold_spans": [["target", "1:0"], ["target", "1:1"]],
        }
    ]
    with httpx.Client(
        base_url="http://localhost", transport=httpx.MockTransport(respond)
    ) as client:
        report = evaluate(client, cases, concurrency=2)
    assert len(report) == 2
    for row in report:
        assert row["correctness"] == 1
        assert row["recall_at_5"] == 0.5
        assert row["hit_at_5"] == 1
        assert row["mrr_at_5"] == 0.5


def test_abstention_with_evidence_is_not_a_correct_response():
    def respond(_):
        return httpx.Response(
            200, json={"status": "insufficient_evidence", "evidence": [{"id": "E1"}]}
        )

    cases = [
        {
            "id": "unknown",
            "family": "reviewed_abstention",
            "request": {"question": "Unknown"},
            "expected": {"status": "insufficient_evidence"},
        }
    ]
    with httpx.Client(
        base_url="http://localhost", transport=httpx.MockTransport(respond)
    ) as client:
        result = evaluate(client, cases)
    assert result[0]["correctness"] == 0.0


def test_gate_fails_on_low_recall_or_correctness_even_when_http_passes():
    group = {"http_error_rate": 0, "recall_at_5": 0.75, "correctness": 0.9}
    assert passes([group])
    assert not passes([group], min_recall=0.8)
    assert not passes([group], min_correctness=1)
    assert not passes([{**group, "recall_at_5": None}], min_recall=0.8)
    assert passes([group], min_recall=0.75, min_correctness=0.9)
