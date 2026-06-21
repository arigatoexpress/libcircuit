# PROJECT_NAME

One-line description. Composable · model-agnostic · deployment-agnostic.

## Quickstart
```bash
cp .env.example .env        # fill in what you need
make install                # or: pip install -e . / npm ci
make test && make eval      # the spec must pass first
python -m src --help        # CLI; everything is also importable as a library
```

## Run it your way (deployment-agnostic)
- **Process:** `python -m src serve` (or `node src/cli.js serve`)
- **Docker:** `docker build -t project . && docker run --env-file .env project`
- Same code path either way — the container only adds the runtime, not behavior.

## Swap the model (model-agnostic)
Set in `.env` — nothing else changes:
```
LLM_PROVIDER=anthropic        # anthropic | openai-compatible | local
LLM_MODEL=claude-fable-5
LLM_BASE_URL=                 # set for local/proxy (e.g. http://localhost:11435/v1)
LLM_API_KEY=...
```
Adapters live in `src/providers/`. Core logic imports the interface, never a vendor SDK.

## Why this shape
See [AGENTS.md](AGENTS.md). Short version: every piece works on its own, the model
and the deployment target are config not assumptions, and `evals/` is the spec.
