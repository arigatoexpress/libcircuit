.PHONY: install test eval lint run run-ks docker
install:  ; pip install -e ".[dev]"
test:     ; python -m pytest -q
eval:     ; python evals/eval_circuit.py
lint:     ; ruff check .
run:      ; python -m src breaker --threshold 3 --failures 4
run-ks:   ; python -m src killswitch --threshold 10 --values 5 8 12 7
docker:   ; docker build -t libcircuit . && docker run --rm libcircuit breaker --threshold 3 --failures 4
