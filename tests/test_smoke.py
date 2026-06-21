"""Unit tests — no network, no real model. Inject a fake LLM to test composition."""
from src.core import summarize


class FakeLLM:
    def __init__(self, reply="ok"):
        self.reply = reply
        self.seen = None

    def complete(self, prompt: str, **kw) -> str:
        self.seen = prompt
        return self.reply


def test_summarize_injects_llm():
    fake = FakeLLM("A one-line summary.")
    out = summarize("some long text", llm=fake)
    assert out == "A one-line summary."
    assert "some long text" in fake.seen  # prompt was composed correctly


def test_summarize_empty_is_noop():
    # No LLM call for empty input — pure, deterministic.
    assert summarize("   ", llm=None) == ""
