# syntax=docker/dockerfile:1
# One Dockerfile, two images (built from the repository root):
#   docker build --target bot    -t abbybot-bot .
#   docker build --target worker -t abbybot-worker .
# Each image only holds its own package, abbybot-core and their dependencies.

ARG PYTHON_VERSION=3.14

FROM ghcr.io/astral-sh/uv:0.13 AS uv

# --- Build: resolve the locked dependencies into /app/.venv -------------------
FROM python:${PYTHON_VERSION}-slim-trixie AS build-base
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /src
COPY pyproject.toml uv.lock ./
COPY core core
COPY discord-abbybot discord-abbybot
COPY worker worker

FROM build-base AS build-bot
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable --package abbybot-bot

FROM build-base AS build-worker
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable --package abbybot-worker

# --- Runtime -------------------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim-trixie AS runtime
RUN useradd --system --uid 10001 --home-dir /app abby
WORKDIR /app
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

FROM runtime AS worker
COPY --from=build-worker /app/.venv /app/.venv
USER abby
CMD ["abbybot-worker"]

# The bot image also carries the migrations, so it can run `alembic upgrade head`.
FROM runtime AS bot
COPY --from=build-bot /app/.venv /app/.venv
COPY alembic.ini ./
COPY database database
USER abby
CMD ["abbybot-bot"]
