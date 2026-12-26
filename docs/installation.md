# Installation

There are two ways to run AbbyBot:

- **[Development](#development):** the bot and the worker run on your machine with `uv`; PostgreSQL, Redis and S3 storage run locally or in Docker.
- **[Docker](#docker):** everything runs in containers with one command.

Both read their settings from a `.env` file at the repository root.

## 1. Create the Discord application

1. Create an application in the [Discord Developer Portal](https://discord.com/developers/applications) and add a bot to it.
2. Copy the bot token. Keep it secret.
3. Under *Bot → Privileged Gateway Intents*, enable **Server Members Intent** (used to keep the member list in sync).
4. For the dashboard, open *OAuth2*, copy the client ID and secret, and add these redirects:
   - `http://localhost:5173/api/auth/callback` (development)
   - `http://localhost:8080/api/auth/callback` (Docker)
   - `https://<your domain>/api/auth/callback` (production)
5. Invite the bot with the *Add AbbyBot to a server* button of the dashboard, which asks for every permission it uses. **View Audit Log** is needed for moderation and server logs, **Manage Roles** for automatic roles, and **Timeout Members**, **Kick Members**, **Ban Members** and **Manage Messages** for the moderation commands. If AbbyBot is already in your server, give these permissions to her role, and place that role above the ones she should hand out.

## 2. Configure the environment

```bash
cp .env.example .env
```

| Variable | Required | Description |
|---|---|---|
| `DISCORD_TOKEN` | yes | Bot token. |
| `EMOJIS` | no | Comma-separated custom emojis AbbyBot uses at random, e.g. `<:name:123>,<:other:456>`. |
| `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET` | for the dashboard | OAuth2 credentials of the application. |
| `WEB_URL` | no | Address where users open the dashboard, without a trailing slash (default `http://localhost:5173`). The login redirect is built from it, and `/help` shows it. With Docker, use `DOCKER_WEB_URL` instead. |
| `DATABASE_URL` | yes | PostgreSQL URL, must start with `postgresql+asyncpg://`. |
| `TEST_DATABASE_URL` | no | Enables the database tests. Each test runs in a transaction that is rolled back. |
| `REDIS_URL` | for `/image` and the dashboard | Redis used for the job queue, dashboard sessions, cached Discord data and settings changes. |
| `S3_ENDPOINT_URL`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET` | for `/image` | S3-compatible storage. Leave `S3_ENDPOINT_URL` empty to use AWS S3. |
| `LOG_LEVEL` | no | `DEBUG`, `INFO` (default), `WARNING`... |

If Redis or the storage cannot be reached at startup, the bot still runs: `/image` is disabled, and without Redis dashboard changes take up to 5 minutes to apply.

## Development

### Requirements

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (it installs the right Python by itself)
- PostgreSQL 16 or newer, installed locally or through Docker
- Docker, for Redis and S3 storage (or a local Redis)
- Node.js 22 or newer, for the dashboard interface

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

# 5. Run the dashboard: the API and the interface, each in its own terminal
uv run abbybot-api
cd web && npm install && npm run dev
```

Then open <http://localhost:5173>.

If a local PostgreSQL or Redis already uses port 5432 or 6379, either skip that container or move it with `POSTGRES_PORT` / `REDIS_PORT` in `.env` (and update the URLs to match).

### Slash commands

AbbyBot publishes her commands by herself when she starts, but only if they changed. They are global: every server gets them, also the ones that add her later. If a new command does not show up, reload Discord (Ctrl+R).

The bot owner can repair them from Discord:

```text
@AbbyBot sync        # publish the commands again now
@AbbyBot sync clear  # remove copies that only exist in this server (commands shown twice)
```

### Checks

```bash
uv run ruff check .          # lint
uv run ruff format .         # format
uv run mypy                  # type check (strict)
uv run pytest                # tests (database tests need TEST_DATABASE_URL)
cd web && npm run build      # type check and build of the dashboard
```

The same checks run in GitHub Actions on every pull request, together with the migrations, the seed and the Docker builds.

### Clean-up of old data

The worker deletes what is no longer needed every day at 04:17 (in the time zone of the machine) and each time it starts: servers that removed AbbyBot more than 30 days ago with all their data, users who no longer share a server with her, and image jobs older than a day. Without a running worker nothing is deleted.

### Changing the commands

The website lists the commands from a file generated from the bot's code. After adding or changing one:

```bash
uv run python -m abbybot_bot.catalogue
```

A test fails if you forget.

### Changing the models

```bash
uv run alembic revision --autogenerate -m "describe the change"
uv run alembic upgrade head
```

Review the generated file in `database/migrations/versions/` before committing it, and add its identifier to `REVISIONS` in `core/src/abbybot_core/db/schema.py` (a test fails if you forget).

The bot, the worker and the API check this list when they start. If the database is missing migrations they stop and say which command to run.

## Docker

```bash
docker compose --profile app up -d --build
```

This starts PostgreSQL, Redis and S3 storage, runs the migrations and the seed once, then starts the bot, the worker and the dashboard at <http://localhost:8080>. Inside the containers the database, Redis and storage URLs point to the compose services, so only `DISCORD_TOKEN`, `DISCORD_CLIENT_ID` and `DISCORD_CLIENT_SECRET` (and optionally `EMOJIS`, `LOG_LEVEL`) matter from `.env`.

```bash
docker compose --profile app logs -f bot worker   # follow the logs
docker compose --profile app down                 # stop (add -v to also delete the data)
```

The images can also be built on their own:

```bash
docker build --target bot -t abbybot-bot .
docker build --target worker -t abbybot-worker .
docker build --target api -t abbybot-api .
```

> The bundled SeaweedFS storage accepts any credentials and is meant for development only. In production, serve the dashboard over HTTPS (set `DOCKER_WEB_URL` to the `https://` address, which also makes its cookies secure) and point the `S3_*` variables to a real S3-compatible service.
