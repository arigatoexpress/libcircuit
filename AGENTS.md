# AGENTS.md — Charter

> Stamp this template for any new project. Replace `PROJECT_NAME` and delete this blockquote.

## What this is
`PROJECT_NAME` — one sentence. No vendor, chain, or platform assumption in that sentence.

## Operating principles (non-negotiable)
1. **Composable** — every capability is a function/CLI subcommand usable in isolation. No god-objects, no hidden global state.
2. **Model-agnostic** — any LLM/provider is selected via env (`LLM_PROVIDER`, `LLM_MODEL`, `LLM_BASE_URL`, `LLM_API_KEY`). No SDK hardcoded in core logic; adapters live at the edge (`src/providers/`).
3. **Deployment-agnostic** — runs as a plain process (`python -m src` / `node src`) AND in Docker, with zero code change. No cloud-specific calls in core; cloud bindings are config.
4. **Evals are the spec** — `evals/` defines correct behavior before code changes. Tests + evals green before merge.
5. **Simplicity first** — delete > add. Extract a shared module only at ≥2 real call-sites. No speculative abstraction.
6. **Surgical diffs** — one concern per PR/commit.

## Layout
- `src/` — library code, importable. `src/cli.*` — thin CLI over the library.
- `src/providers/` — swappable adapters (LLM, storage, transport). Core never imports a vendor SDK directly.
- `tests/` — unit/integration. `evals/` — behavioral golden specs.
- `.github/workflows/ci.yml` — lint + test + eval, actions SHA-pinned, lockfile committed.

## Boundaries
- Secrets via env only; never committed. `.env.example` lists required keys with dummy values.
- No outward side effects (email/deploy/money/trades) without an explicit human gate.
