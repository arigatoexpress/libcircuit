"""Unit tests for libcircuit — no network, no real notifiers."""

from __future__ import annotations

import pytest

from src.core import (
    BreakerOpen,
    CircuitBreaker,
    InMemoryStore,
    KillSwitch,
    State,
    build_breaker,
    default_notifier,
)


class FakeStore(InMemoryStore):
    """Store that exposes its internals for assertions."""


class CountingNotifier:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict | None]] = []

    def __call__(self, message: str, *, level: str = "info", context: dict | None = None) -> None:
        self.calls.append((message, level, context))


def _fail():
    raise RuntimeError("fail")


def _ok():
    return "ok"


# --- CircuitBreaker ----------------------------------------------------------
def test_closed_allows_calls():
    breaker = CircuitBreaker(name="x", failure_threshold=3)
    assert breaker.call(_ok) == "ok"
    assert breaker.state() is State.CLOSED


def test_opens_after_threshold():
    breaker = CircuitBreaker(name="x", failure_threshold=2)
    breaker.call(_ok)
    with pytest.raises(RuntimeError):
        breaker.call(_fail)
    with pytest.raises(RuntimeError):
        breaker.call(_fail)

    with pytest.raises(BreakerOpen):
        breaker.call(_ok)


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.t = start

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


def test_half_open_closes_on_success():
    clock = FakeClock()
    store = FakeStore()
    notifier = CountingNotifier()
    breaker = CircuitBreaker(
        name="x",
        failure_threshold=1,
        recovery_seconds=30.0,
        half_open_max=1,
        store=store,
        notifier=notifier,
        clock=clock,
    )
    with pytest.raises(RuntimeError):
        breaker.call(_fail)
    assert breaker.state() is State.OPEN

    clock.advance(30)
    assert breaker.state() is State.HALF_OPEN
    breaker.call(_ok)
    assert breaker.state() is State.CLOSED
    assert any("closed" in m for m, _, _ in notifier.calls)


def test_half_open_failure_reopens():
    clock = FakeClock()
    store = FakeStore()
    breaker = CircuitBreaker(
        name="x",
        failure_threshold=1,
        recovery_seconds=30.0,
        half_open_max=1,
        store=store,
        clock=clock,
    )
    with pytest.raises(RuntimeError):
        breaker.call(_fail)
    clock.advance(30)
    with pytest.raises(RuntimeError):
        breaker.call(_fail)
    assert breaker.state() is State.OPEN


def test_decorator():
    breaker = CircuitBreaker(name="x", failure_threshold=1, recovery_seconds=1e6)

    @breaker.decorate
    def flaky(ok: bool) -> str:
        if not ok:
            raise RuntimeError("fail")
        return "ok"

    with pytest.raises(RuntimeError):
        flaky(False)
    with pytest.raises(BreakerOpen):
        flaky(True)


def test_notifier_called_on_trip():
    notifier = CountingNotifier()
    breaker = CircuitBreaker(name="x", failure_threshold=1, notifier=notifier)
    with pytest.raises(RuntimeError):
        breaker.call(_fail)
    assert any(level == "error" for _, level, _ in notifier.calls)


def test_store_isolation():
    a = CircuitBreaker(name="a", failure_threshold=1)
    b = CircuitBreaker(name="b", failure_threshold=1)
    with pytest.raises(RuntimeError):
        a.call(_fail)
    assert b.state() is State.CLOSED


def test_prunes_stale_failures():
    clock = FakeClock(1000.0)
    store = FakeStore()
    breaker = CircuitBreaker(name="x", failure_threshold=3, window_seconds=10, store=store, clock=clock)
    # Seed three failures: two outside the 10s window, one inside.
    store.set("libcircuit:x:failures", [clock.t - 20, clock.t - 5, clock.t - 1])
    store.set("libcircuit:x:state", "CLOSED")
    # state() prunes old failures and stays CLOSED because only 1 is in window.
    assert breaker.state() is State.CLOSED


# --- KillSwitch --------------------------------------------------------------
def test_kill_switch_trips_above():
    ks = KillSwitch(name="drawdown", threshold=10.0, mode="above")
    assert ks.update(5.0) is State.CLOSED
    assert ks.update(12.0) is State.OPEN


def test_kill_switch_trips_below():
    ks = KillSwitch(name="balance", threshold=1.0, mode="below")
    assert ks.update(5.0) is State.CLOSED
    assert ks.update(0.5) is State.OPEN


def test_kill_switch_blocks_calls_when_open():
    ks = KillSwitch(name="drawdown", threshold=10.0, mode="above", recovery_seconds=None)
    ks.update(20.0)
    with pytest.raises(BreakerOpen):
        ks.call(_ok)


def test_kill_switch_manual_reset():
    ks = KillSwitch(name="drawdown", threshold=10.0, mode="above", recovery_seconds=None)
    ks.update(20.0)
    assert ks.state() is State.OPEN
    ks.reset()
    assert ks.state() is State.CLOSED


def test_kill_switch_notifies_on_breach():
    notifier = CountingNotifier()
    ks = KillSwitch(name="drawdown", threshold=10.0, mode="above", notifier=notifier)
    ks.update(20.0)
    assert any("breached" in m for m, _, _ in notifier.calls)


# --- factories ---------------------------------------------------------------
def test_default_notifier_is_callable():
    n = default_notifier()  # type: ignore[name-defined]
    n("hello")


def test_build_breaker_defaults():
    breaker = build_breaker("demo")
    assert breaker.name == "demo"
