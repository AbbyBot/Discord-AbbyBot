# Installation

There are two ways to run AbbyBot:

- **[Development](#development):** the bot and the worker run on your machine with `uv`; PostgreSQL, Redis and S3 storage run locally or in Docker.
- **[Docker](#docker):** everything runs in containers with one command.

Both read their settings from a `.env` file at the repository root.

## 1. Create the Discord application

1. Create an application in the [Discord Developer Portal](https://discord.com/developers/applications) and add a bot to it.
2. Copy the bot token. Keep it secret.
3. Under *Bot → Privileged Gateway Intents*, enable **Server Members Intent** (used to keep the member list in sync).
4. Invite the bot with the `bot` and `applications.commands` scopes.

## 2. Configure the environment

```bash
cp .env.example .env
```

| Variable | Required | Description |
|---|---|---|
| `DISCORD_TOKEN` | yes | Bot token. |
| `DEV_GUILD_ID` | no | **Server** ID (not a channel ID) where slash commands are synced instantly at startup. Leave empty in production. |
| `EMOJIS` | no | Comma-separated custom emojis Abby uses at random, e.g. `<:name:123>,<:other:456>`. |
| `DATABASE_URL` | yes | PostgreSQL URL, must start with `postgresql+asyncpg://`. |
| `TEST_DATABASE_URL` | no | Enables the database tests. Each test runs in a transaction that is rolled back. |
| `REDIS_URL` | for `/image` | Redis used as the job queue. |
| `S3_ENDPOINT_URL`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET` | for `/image` | S3-compatible storage. Leave `S3_ENDPOINT_URL` empty to use AWS S3. |
| `LOG_LEVEL` | no | `DEBUG`, `INFO` (default), `WARNING`... |

If Redis or the storage cannot be reached at startup, the bot still runs and only `/image` is disabled.

## Development

### Requirements

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (it installs the right Python by itself)
- PostgreSQL 16 or newer, installed locally or through Docker
- Docker, for Redis and S3 storage (or a local Redis)

### Steps

From the repository root:

```bash
# 1. Install every package and the dev tools
uv sync

# 2. Infrastructure: Redis + S3 storage (add `--profile db` for PostgreSQL too)
docker compose up -d

# 3. Create the tables and load the reference data (both are safe to run again)
uv run alembic upgrade head
uv run python -m abbybot_core.seed

# 4. Run the worker and the bot, each in its own terminal
uv run abbybot-worker
uv run abbybot-bot
```

If a local PostgreSQL or Redis already uses port 5432 or 6379, either skip that container or move it with `POSTGRES_PORT` / `REDIS_PORT` in `.env` (and update the URLs to match).

### Slash commands

With `DEV_GUILD_ID` set, commands are synced to that server on every start and show up immediately. Global sync is manual, from Discord, by the bot owner:

```text
@AbbyBot sync global        # publish commands everywhere (may take a while to appear)
@AbbyBot sync clear-global  # remove stale global commands (e.g. from an older version)
```

### Checks

```bash
uv run ruff check .          # lint
uv run ruff format .         # format
uv run mypy                  # type check (strict)
uv run pytest                # tests (database tests need TEST_DATABASE_URL)
```

The same checks run in GitHub Actions on every pull request, together with the migrations, the seed and the Docker builds.

### Changing the models

```bash
uv run alembic revision --autogenerate -m "describe the change"
uv run alembic upgrade head
```

Review the generated file in `database/migrations/versions/` before committing it.

## Docker

```bash
docker compose --profile app up -d --build
```

This starts PostgreSQL, Redis and S3 storage, runs the migrations and the seed once, then starts the bot and the worker. Inside the containers the database, Redis and storage URLs point to the compose services, so only `DISCORD_TOKEN` (and optionally `DEV_GUILD_ID`, `EMOJIS`, `LOG_LEVEL`) matter from `.env`.

```bash
docker compose --profile app logs -f bot worker   # follow the logs
docker compose --profile app down                 # stop (add -v to also delete the data)
```

The images can also be built on their own:

```bash
docker build --target bot -t abbybot-bot .
docker build --target worker -t abbybot-worker .
```

> The bundled SeaweedFS storage accepts any credentials and is meant for development only. In production, point the `S3_*` variables to a real S3-compatible service.
