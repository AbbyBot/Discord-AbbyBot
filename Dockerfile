# syntax=docker/dockerfile:1
# One Dockerfile, three images (built from the repository root):
#   docker build --target bot    -t abbybot-bot .
#   docker build --target worker -t abbybot-worker .
#   docker build --target api    -t abbybot-api .
# Each image only holds its own package, abbybot-core and their dependencies. The api image also
# serves the built dashboard.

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
COPY api api

FROM build-base AS build-bot
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable --package abbybot-bot

FROM build-base AS build-worker
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable --package abbybot-worker

FROM build-base AS build-api
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable --package abbybot-api

FROM node:22-slim AS build-web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund
COPY web .
RUN npm run build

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

FROM runtime AS api
COPY --from=build-api /app/.venv /app/.venv
COPY --from=build-web /web/dist /app/web
ENV WEB_DIST_DIR=/app/web \
    API_HOST=0.0.0.0 \
    API_PORT=8000
EXPOSE 8000
USER abby
CMD ["abbybot-api"]

# The bot image also carries the migrations, so it can run `alembic upgrade head`.
FROM runtime AS bot
# For /radio.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build-bot /app/.venv /app/.venv
COPY alembic.ini ./
COPY database database
USER abby
CMD ["abbybot-bot"]
