FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    UV_LINK_MODE=copy

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev && \
    uv run --no-sync python -c "import duckdb; c = duckdb.connect(); c.execute('INSTALL fts; LOAD fts;')" --no-install-project

COPY src ./src
COPY infra/certs ./infra/certs

RUN uv sync --frozen --no-dev && \
    uv run --no-sync python -c "import duckdb; c = duckdb.connect(); c.execute('INSTALL fts; LOAD fts;')"
