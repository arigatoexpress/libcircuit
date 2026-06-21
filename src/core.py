"""libcircuit — composable circuit breaker and kill-switch.

Core is stdlib-only, importable as a library and runnable as a CLI. State can be
kept in-memory (default) or behind any ``Store`` adapter so the same breaker
works in a single process, across threads, or across containers.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Protocol, TypeVar, runtime_checkable

T = TypeVar("T")

Clock = Callable[[], float]


class State(Enum):
    CLOSED = auto()      # normal operation
    OPEN = auto()        # failing fast
    HALF_OPEN = auto()   # probing recovery


class BreakerOpen(Exception):
    """Raised when a call is rejected because the circuit is OPEN."""

    def __init__(self, name: str, retry_after: float | None = None) -> None:
        self.name = name
        self.retry_after = retry_after
        msg = f"circuit '{name}' is OPEN"
        if retry_after is not None:
            msg += f"; retry after {retry_after:.1f}s"
        super().__init__(msg)


@runtime_checkable
class Store(Protocol):
    """Minimal state store protocol. In-memory default ships with the package."""

    def get(self, key: str, default: Any = None) -> Any: ...
    def set(self, key: str, value: Any) -> None: ...


class InMemoryStore:
    """Default in-process store. Not shared across processes."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value


@runtime_checkable
class Notifier(Protocol):
    """Called on state transitions. Injectable for logs, metrics, pages, etc."""

    def __call__(self, message: str, *, level: str = "info", context: dict[str, Any] | None = None) -> None: ...


class NoopNotifier:
    def __call__(self, message: str, *, level: str = "info", context: dict[str, Any] | None = None) -> None:
        pass


class ConsoleNotifier:
    def __call__(self, message: str, *, level: str = "info", context: dict[str, Any] | None = None) -> None:
        ctx = f" {context}" if context else ""
        print(f"[{level}] {message}{ctx}")


@dataclass
class CircuitBreaker:
    """Generic circuit breaker with pluggable state store, notifier, and clock.

    ``failure_threshold`` consecutive/rolling failures within ``window_seconds``
    trip the breaker to OPEN. After ``recovery_seconds`` it enters HALF_OPEN and
    allows up to ``half_open_max`` probe calls. Probes must all succeed to close
    the circuit; any failure re-opens it.
    """

    name: str
    failure_threshold: int = 5
    recovery_seconds: float = 30.0
    window_seconds: float = 60.0
    half_open_max: int = 1
    store: Store = field(default_factory=InMemoryStore)
    notifier: Notifier = field(default_factory=NoopNotifier)
    clock: Clock = field(default=time.monotonic)

    def __post_init__(self) -> None:
        if self.failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")

    def _state_key(self, suffix: str) -> str:
        return f"libcircuit:{self.name}:{suffix}"

    def _load(self) -> tuple[State, list[float], int, float | None]:
        state_name = self.store.get(self._state_key("state"), "CLOSED")
        failures = self.store.get(self._state_key("failures"), [])
        probes = self.store.get(self._state_key("probes"), 0)
        opened_at = self.store.get(self._state_key("opened_at"), None)
        if not isinstance(failures, list):
            failures = []
        try:
            state = State[state_name]
        except KeyError:
            state = State.CLOSED
        return state, failures, probes, opened_at

    def _save(self, state: State, failures: list[float], probes: int, opened_at: float | None) -> None:
        self.store.set(self._state_key("state"), state.name)
        self.store.set(self._state_key("failures"), failures)
        self.store.set(self._state_key("probes"), probes)
        self.store.set(self._state_key("opened_at"), opened_at)

    def _prune_failures(self, failures: list[float]) -> list[float]:
        cutoff = self.clock() - self.window_seconds
        return [t for t in failures if t > cutoff]

    def state(self) -> State:
        state, failures, probes, opened_at = self._load()
        return self._resolve_state(state, failures, probes, opened_at)

    def _resolve_state(
        self, state: State, failures: list[float], probes: int, opened_at: float | None
    ) -> State:
        now = self.clock()
        failures = self._prune_failures(failures)
        if state is State.OPEN and opened_at is not None and now - opened_at >= self.recovery_seconds:
            state = State.HALF_OPEN
            probes = 0
            self._save(state, failures, probes, opened_at)
            self.notifier(
                f"circuit '{self.name}' entering HALF_OPEN",
                level="warning",
                context={"name": self.name, "state": state.name},
            )
        return state

    def _trip(self, failures: list[float]) -> None:
        now = self.clock()
        self._save(State.OPEN, failures, 0, now)
        self.notifier(
            f"circuit '{self.name}' tripped OPEN",
            level="error",
            context={"name": self.name, "failures": len(failures), "threshold": self.failure_threshold},
        )

    def _close(self) -> None:
        self._save(State.CLOSED, [], 0, None)
        self.notifier(
            f"circuit '{self.name}' closed",
            level="info",
            context={"name": self.name, "state": "CLOSED"},
        )

    def record_success(self) -> None:
        state, failures, probes, opened_at = self._load()
        state = self._resolve_state(state, failures, probes, opened_at)
        if state is State.HALF_OPEN:
            probes += 1
            if probes >= self.half_open_max:
                self._close()
            else:
                self._save(state, [], probes, opened_at)
        else:
            # Success in CLOSED state just clears stale failures.
            failures = self._prune_failures(failures)
            self._save(state, failures, 0, None)

    def record_failure(self) -> None:
        state, failures, probes, opened_at = self._load()
        state = self._resolve_state(state, failures, probes, opened_at)
        now = self.clock()

        if state is State.HALF_OPEN:
            # Probe failed -> back to OPEN.
            failures.append(now)
            self._trip(failures)
            return

        failures = self._prune_failures(failures)
        failures.append(now)
        if len(failures) >= self.failure_threshold:
            self._trip(failures)
        else:
            self._save(State.CLOSED, failures, 0, None)

    def call(self, fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """Execute ``fn`` under the breaker. Failures are recorded automatically."""
        state = self.state()
        if state is State.OPEN:
            _, _, _, opened_at = self._load()
            retry_after = None
            if opened_at is not None:
                retry_after = max(0.0, self.recovery_seconds - (self.clock() - opened_at))
            raise BreakerOpen(self.name, retry_after)

        # HALF_OPEN: only allow probe calls up to half_open_max.
        if state is State.HALF_OPEN:
            _, _, probes, _ = self._load()
            if probes >= self.half_open_max:
                raise BreakerOpen(self.name, 0.0)

        try:
            result = fn(*args, **kwargs)
        except Exception:
            self.record_failure()
            raise
        self.record_success()
        return result

    def decorate(self, fn: Callable[..., T]) -> Callable[..., T]:
        """Decorator form. ``@breaker.decorate`` wraps a function."""

        def wrapper(*args: Any, **kwargs: Any) -> T:
            return self.call(fn, *args, **kwargs)

        return wrapper


class KillSwitch:
    """Drawdown / threshold kill-switch built on a CircuitBreaker.

    Instead of counting failures, it tracks a metric value (e.g., portfolio
    drawdown, queue depth, error rate). When the metric crosses ``threshold``,
    the underlying breaker trips. ``recovery_seconds`` and ``half_open_max``
    control automatic recovery, or set ``recovery_seconds=None`` for manual-only
    recovery via ``reset()``.
    """

    def __init__(
        self,
        name: str,
        threshold: float,
        *,
        mode: str = "above",  # "above" | "below"
        recovery_seconds: float | None = None,
        half_open_max: int = 1,
        store: Store | None = None,
        notifier: Notifier | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.name = name
        self.threshold = threshold
        self.mode = mode
        self._notifier = notifier or NoopNotifier()
        self._breaker = CircuitBreaker(
            name=name,
            failure_threshold=1,
            recovery_seconds=recovery_seconds if recovery_seconds is not None else 1e12,
            window_seconds=1.0,
            half_open_max=half_open_max,
            store=store or InMemoryStore(),
            notifier=self._notifier,
            clock=clock or time.monotonic,
        )

    def _metric_key(self) -> str:
        return f"libcircuit:{self.name}:metric"

    def _is_breach(self, value: float) -> bool:
        if self.mode == "above":
            return value > self.threshold
        if self.mode == "below":
            return value < self.threshold
        raise ValueError(f"mode must be 'above' or 'below', got {self.mode!r}")

    def update(self, value: float) -> State:
        """Feed a new metric reading. Returns the resulting state."""
        store = self._breaker.store
        store.set(self._metric_key(), value)
        if self._is_breach(value):
            self._breaker.record_failure()
            self._notifier(
                f"kill-switch '{self.name}' breached threshold {self.threshold} with {value}",
                level="error",
                context={"name": self.name, "threshold": self.threshold, "value": value, "mode": self.mode},
            )
        else:
            self._breaker.record_success()
        return self.state()

    def state(self) -> State:
        return self._breaker.state()

    def reset(self) -> None:
        """Manual recovery: close the switch and clear metric."""
        self._breaker._close()  # noqa: SLF001 — intentional internal reset.
        self._breaker.store.set(self._metric_key(), None)

    def call(self, fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        return self._breaker.call(fn, *args, **kwargs)

    def decorate(self, fn: Callable[..., T]) -> Callable[..., T]:
        return self._breaker.decorate(fn)


def default_notifier() -> Notifier:
    """Return a console notifier; useful for CLI/demos."""
    return ConsoleNotifier()


def build_breaker(
    name: str,
    *,
    failure_threshold: int = 5,
    recovery_seconds: float = 30.0,
    window_seconds: float = 60.0,
    store: Store | None = None,
    notifier: Notifier | None = None,
) -> CircuitBreaker:
    """Convenience factory for the common case."""
    return CircuitBreaker(
        name=name,
        failure_threshold=failure_threshold,
        recovery_seconds=recovery_seconds,
        window_seconds=window_seconds,
        store=store or InMemoryStore(),
        notifier=notifier or NoopNotifier(),
    )


def build_kill_switch(
    name: str,
    threshold: float,
    *,
    mode: str = "above",
    recovery_seconds: float | None = None,
    store: Store | None = None,
    notifier: Notifier | None = None,
) -> KillSwitch:
    """Convenience factory for drawdown / threshold halts."""
    return KillSwitch(
        name=name,
        threshold=threshold,
        mode=mode,
        recovery_seconds=recovery_seconds,
        store=store,
        notifier=notifier,
    )
