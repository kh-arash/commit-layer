FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS base

RUN apt-get update \
    && apt-get upgrade --yes \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src ./src
COPY packages ./packages
RUN uv sync --frozen --no-dev

ENV PYTHONUNBUFFERED=1
ENV PATH="/workspace/.venv/bin:$PATH"

FROM base AS test
RUN uv sync --frozen --all-extras
COPY apps ./apps
COPY demo ./demo
COPY examples ./examples
COPY scripts ./scripts
COPY tests ./tests
COPY alembic.ini ./

FROM base AS runtime
COPY apps/__init__.py ./apps/__init__.py
COPY apps/api ./apps/api
COPY apps/property_operations_api ./apps/property_operations_api
COPY apps/worker ./apps/worker
COPY demo/__init__.py ./demo/__init__.py
COPY demo/property_operations ./demo/property_operations
COPY alembic.ini ./