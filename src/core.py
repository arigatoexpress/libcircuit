"""Core library — composable, importable, no I/O assumptions.

Every public function here works standalone and is unit-testable without a server,
a cloud, or a specific model. The CLI and any server are thin wrappers over these.
"""
from __future__ import annotations

from .providers.llm import LLM, get_llm


def summarize(text: str, llm: LLM | None = None) -> str:
    """Example capability: summarize text. `llm` is injectable for tests/composition.

    Composable: pass any LLM (or a fake in tests). Model-agnostic: default comes
    from env via get_llm(). Deployment-agnostic: pure function, no global state.
    """
    if not text.strip():
        return ""
    llm = llm or get_llm()
    return llm.complete(f"Summarize in one sentence:\n\n{text}").strip()
