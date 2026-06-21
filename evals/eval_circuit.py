"""Behavioral evals for libcircuit — the spec."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core import BreakerOpen, CircuitBreaker, KillSwitch, State


def eval_breaker_opens_after_threshold() -> bool:
    breaker = CircuitBreaker(name="eval", failure_threshold=2, recovery_seconds=1e6)
    breaker.call(lambda: (_ for _ in ()).throw(RuntimeError("1"))) if False else None
    for _ in range(2):
        try:
            breaker.call(lambda: (_ for _ in ()).throw(RuntimeError("fail")))
        except RuntimeError:
            pass
    try:
        breaker.call(lambda: "ok")
        return False
    except BreakerOpen:
        return True


def eval_breaker_half_open_recovery() -> bool:
    breaker = CircuitBreaker(name="eval", failure_threshold=1, recovery_seconds=0.0, half_open_max=1)
    try:
        breaker.call(lambda: (_ for _ in ()).throw(RuntimeError("fail")))
    except RuntimeError:
        pass
    # Recovery timeout is 0, so next call enters HALF_OPEN and a success closes it.
    breaker.call(lambda: "ok")
    return breaker.state() is State.CLOSED


def eval_killswitch_drawdown_halt() -> bool:
    ks = KillSwitch(name="eval", threshold=10.0, mode="above", recovery_seconds=None)
    for v in [5.0, 8.0, 12.0]:
        ks.update(v)
    return ks.state() is State.OPEN


def eval_killswitch_allows_normal_operation() -> bool:
    ks = KillSwitch(name="eval", threshold=10.0, mode="above")
    for v in [1.0, 2.0, 3.0]:
        ks.update(v)
    return ks.state() is State.CLOSED


EVALS = [
    eval_breaker_opens_after_threshold,
    eval_breaker_half_open_recovery,
    eval_killswitch_drawdown_halt,
    eval_killswitch_allows_normal_operation,
]


def main() -> int:
    failed = [e.__name__ for e in EVALS if not e()]
    if failed:
        print("FAIL:", ", ".join(failed))
        return 1
    print(f"PASS: {len(EVALS)} evals")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
