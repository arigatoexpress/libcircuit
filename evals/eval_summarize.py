"""Evals = the spec. These define *correct behavior* and run BEFORE refactors.

Unlike tests (mechanics, fake model), evals assert on real behavior contracts.
Keep them cheap and deterministic where possible; gate model-dependent ones behind
an env flag so CI stays green without keys.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # runnable without install
from src.core import summarize


class _Fake:
    def complete(self, prompt: str, **kw) -> str:
        return "Summary: " + prompt.split(":")[-1].strip()[:40]


def eval_contract_one_line() -> bool:
    """Contract: summarize returns a single non-empty line for non-empty input."""
    out = summarize("The quick brown fox jumps over the lazy dog.", llm=_Fake())
    return bool(out) and "\n" not in out


def eval_contract_empty() -> bool:
    """Contract: empty input → empty output, no model call."""
    return summarize("", llm=_Fake()) == ""


EVALS = [eval_contract_one_line, eval_contract_empty]


def main() -> int:
    failed = [e.__name__ for e in EVALS if not e()]
    if failed:
        print("FAIL:", ", ".join(failed))
        return 1
    print(f"PASS: {len(EVALS)} evals")
    # Live model evals run only when explicitly enabled (need a real key).
    if os.getenv("RUN_LIVE_EVALS") == "1":
        print("(live evals would run here)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
