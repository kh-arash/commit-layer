FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

WORKDIR /workspace
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY packages ./packages
COPY apps ./apps
COPY demo ./demo
COPY scripts ./scripts
COPY tests ./tests
COPY alembic.ini ./
RUN uv sync --frozen

ENV PYTHONUNBUFFERED=1