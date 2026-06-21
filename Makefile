.PHONY: install test eval lint run docker
install:  ; pip install -e ".[dev,anthropic,openai]"
test:     ; pytest -q
eval:     ; python evals/eval_summarize.py
lint:     ; ruff check .
run:      ; python -m src summarize --text "hello world"
docker:   ; docker build -t project . && docker run --rm --env-file .env project summarize --text hi
