"""Model-agnostic LLM adapter.

Core code imports `get_llm()` and calls `.complete(prompt)`. The concrete provider
is chosen by env at the edge — no vendor SDK is imported by core logic. Add a new
backend by writing one class with a `.complete()` method and registering it below.
"""
from __future__ import annotations

import os
from typing import Protocol


class LLM(Protocol):
    def complete(self, prompt: str, **kw) -> str: ...


class AnthropicLLM:
    """Default. Uses the Anthropic SDK; latest model via LLM_MODEL."""

    def __init__(self, model: str, api_key: str | None):
        self.model = model
        self._key = api_key

    def complete(self, prompt: str, **kw) -> str:
        from anthropic import Anthropic  # imported lazily so core stays SDK-free

        client = Anthropic(api_key=self._key)
        msg = client.messages.create(
            model=self.model,
            max_tokens=kw.get("max_tokens", 1024),
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(b.text for b in msg.content if b.type == "text")


class OpenAICompatibleLLM:
    """Any OpenAI-compatible endpoint: local proxy, vLLM, Ollama /v1, etc."""

    def __init__(self, model: str, base_url: str, api_key: str | None):
        self.model = model
        self.base_url = base_url
        self._key = api_key or "not-needed"

    def complete(self, prompt: str, **kw) -> str:
        from openai import OpenAI

        client = OpenAI(base_url=self.base_url, api_key=self._key)
        r = client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=kw.get("max_tokens", 1024),
        )
        return r.choices[0].message.content or ""


def get_llm() -> LLM:
    """Factory: read env, return the configured backend. The only env-coupled point."""
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
    model = os.getenv("LLM_MODEL", "claude-fable-5")
    base_url = os.getenv("LLM_BASE_URL") or ""
    api_key = os.getenv("LLM_API_KEY") or None

    if provider in ("openai-compatible", "local"):
        if not base_url:
            base_url = "http://localhost:11434/v1"  # sane local default (Ollama)
        return OpenAICompatibleLLM(model, base_url, api_key)
    return AnthropicLLM(model, api_key)
