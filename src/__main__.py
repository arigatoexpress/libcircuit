"""Thin CLI over libcircuit."""

from __future__ import annotations

import argparse

from .core import BreakerOpen, CircuitBreaker, ConsoleNotifier, KillSwitch


def _demo_fn(ok: bool) -> str:
    if not ok:
        raise RuntimeError("boom")
    return "ok"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="libcircuit", description="Circuit breaker / kill-switch CLI demo.")
    sub = p.add_subparsers(dest="cmd", required=True)

    # breaker demo
    b = sub.add_parser("breaker", help="Run a circuit-breaker demo.")
    b.add_argument("--threshold", type=int, default=3, help="Failure threshold.")
    b.add_argument("--recovery", type=float, default=2.0, help="Recovery seconds.")
    b.add_argument("--failures", type=int, default=4, help="Number of failures to inject.")

    # killswitch demo
    k = sub.add_parser("killswitch", help="Run a kill-switch demo.")
    k.add_argument("--threshold", type=float, default=10.0, help="Threshold value.")
    k.add_argument("--mode", choices=["above", "below"], default="above")
    k.add_argument("--values", nargs="+", type=float, default=[5.0, 8.0, 12.0, 7.0], help="Metric readings.")

    args = p.parse_args(argv)

    if args.cmd == "breaker":
        breaker = CircuitBreaker(
            name="demo",
            failure_threshold=args.threshold,
            recovery_seconds=args.recovery,
            notifier=ConsoleNotifier(),
        )
        for i in range(args.failures):
            try:
                breaker.call(_demo_fn, False)
            except BreakerOpen as exc:
                print(f"call {i + 1}: {exc}")
                break
            except RuntimeError:
                print(f"call {i + 1}: function failed")
        print(f"final state: {breaker.state().name}")
        return 0

    if args.cmd == "killswitch":
        ks = KillSwitch(
            name="demo",
            threshold=args.threshold,
            mode=args.mode,
            recovery_seconds=None,
            notifier=ConsoleNotifier(),
        )
        for value in args.values:
            state = ks.update(value)
            print(f"metric {value} -> {state.name}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
