FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY main.py ./
COPY src ./src

# Print the logs as they happen
ENV PYTHONUNBUFFERED=1
USER nobody

# Exec form: Python is the main process, so it receives SIGTERM
ENTRYPOINT [".venv/bin/python", "main.py"]
