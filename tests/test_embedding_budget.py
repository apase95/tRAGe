import pytest

from trage.indexing import paced_embedder
from trage.trace_adapter import tool_signal


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Error: Not enough seats on flight X39", "INSUFFICIENT_SEATS"),
        ("Error: Gift card balance is not enough", "INSUFFICIENT_BALANCE"),
        ("Error: User private@example.test not found", "NOT_FOUND"),
        ("This might be a timeout or a missing user", None),
    ],
)
def test_tool_error_text_maps_to_allowlisted_categories_only(text, expected):
    assert tool_signal({"content": text, "error": True}) == ("unknown", expected)
    assert tool_signal({"content": text, "error": False}) == ("unknown", None)


def test_embedding_budget_is_lazy_and_counts_retries_by_text():
    elapsed = 0
    attempts = []
    initialized = []

    class RateLimit(RuntimeError):
        code = 429

    def wait(seconds):
        nonlocal elapsed
        elapsed += seconds

    def factory():
        initialized.append(True)

        def embed(texts):
            attempts.append((elapsed, len(texts)))
            if len(attempts) == 1:
                raise RateLimit
            return [[1.0] for _ in texts]

        return embed

    invoke = paced_embedder(
        factory, texts_per_minute=32, clock=lambda: elapsed, wait=wait
    )
    assert initialized == []
    assert len(invoke(["text"] * 20)) == 20
    assert initialized == [True]
    assert attempts == [(0, 20), (61, 20)]


def test_permanent_embedding_failure_is_not_retried():
    def reject(_):
        raise ValueError("permanent")

    def must_not_wait(_):
        pytest.fail("permanent errors should not back off")

    invoke = paced_embedder(lambda: reject, texts_per_minute=60, wait=must_not_wait)
    with pytest.raises(ValueError, match="permanent"):
        invoke(["text"])
