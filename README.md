# libcircuit

A composable, deployment-agnostic **circuit breaker and kill-switch** library.
Core is stdlib-only; state store and notifier are pluggable protocols so the same
code runs in-process, across threads, or across containers.

## Quickstart

```python
from src.core import CircuitBreaker

breaker = CircuitBreaker(name="payments", failure_threshold=3, recovery_seconds=30)
result = breaker.call(some_unreliable_function)

# Or as a decorator
@breaker.decorate
def flaky(): ...
```

## Kill-switch (drawdown / threshold halt)

```python
from src.core import KillSwitch

ks = KillSwitch(name="portfolio", threshold=-0.05, mode="below")
ks.update(current_drawdown)
ks.call(place_order, ...)  # raises BreakerOpen when tripped
```

## Install & verify

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
make test && make eval
```

## CLI demo

```bash
python -m src breaker --threshold 3 --failures 4
python -m src killswitch --threshold 10 --values 5 8 12 7
```
