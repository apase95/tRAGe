import httpx

from trage.evaluate import evaluate, matches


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
