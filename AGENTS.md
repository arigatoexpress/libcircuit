# AGENTS.md — libcircuit

## What this is
`libcircuit` — a composable, deployment-agnostic circuit breaker and kill-switch library for agent/tool/system safety. No vendor, chain, or platform assumption.

## Operating principles (non-negotiable)
1. **Composable** — every capability is a function/class usable in isolation. No god-objects, no hidden global state.
2. **Model-agnostic** — no LLM dependency; core is pure Python stdlib.
3. **Deployment-agnostic** — runs as a plain process (`python -m src`) AND in Docker, with zero code change. State can be in-memory or behind any `Store` adapter.
4. **Evals are the spec** — `evals/` defines correct behavior before code changes. Tests + evals green before merge.
5. **Simplicity first** — delete > add. Extract a shared module only at ≥2 real call-sites.
6. **Surgical diffs** — one concern per PR/commit.

## Layout
- `src/core.py` — library code, importable. `src/__main__.py` — thin CLI over the library.
- `tests/` — unit/integration. `evals/` — behavioral golden specs.
- `.github/workflows/ci.yml` — lint + test + eval.

## Boundaries
- Secrets via env only; never committed. `.env.example` lists required keys with dummy values.
- No outward side effects (email/deploy/money/trades) without an explicit human gate.
