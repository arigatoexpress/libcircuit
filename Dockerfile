# Deployment-agnostic: identical behavior to `python -m src`. Container adds runtime, not logic.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir -e ".[anthropic,openai]"
ENTRYPOINT ["python", "-m", "src"]
