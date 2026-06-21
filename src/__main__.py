"""Thin CLI over the library. `python -m src --help`.

The CLI adds no logic — it only parses args and calls `src.core`. Anything the CLI
can do, an importer can do by calling the same function.
"""
from __future__ import annotations

import argparse
import sys

from .core import summarize


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="project", description="Composable CLI over the library.")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("summarize", help="Summarize stdin or --text.")
    s.add_argument("--text", default=None)

    args = p.parse_args(argv)

    if args.cmd == "summarize":
        text = args.text if args.text is not None else sys.stdin.read()
        print(summarize(text))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
