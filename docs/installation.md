# Installation

There are three ways to run AbbyBot:

- **[Development](#development):** the bot and the worker run on your machine with `uv`; PostgreSQL, Redis and S3 storage run locally or in Docker.
- **[Docker](#docker):** everything runs in containers with one command.
- **[Server with systemd](#server-with-systemd):** for production, as system services behind Apache.

The first two read their settings from a `.env` file at the repository root; the server has its own file, with the same variables.

## 1. Create the Discord application

1. Create an application in the [Discord Developer Portal](https://discord.com/developers/applications) and add a bot to it.
2. Copy the bot token. Keep it secret.
3. Under *Bot → Privileged Gateway Intents*, enable **Server Members Intent** (used to keep the member list in sync).
4. For the dashboard, open *OAuth2*, copy the client ID and secret, and add these redirects:
   - `http://localhost:5173/api/auth/callback` (development)
   - `http://localhost:8080/api/auth/callback` (Docker)
   - `https://<your domain>/api/auth/callback` (production)
5. Invite the bot with the *Add AbbyBot to a server* button of the dashboard, which asks for every permission it uses. **View Audit Log** is needed for moderation and server logs, **Manage Roles** for automatic roles, and **Timeout Members**, **Kick Members**, **Ban Members** and **Manage Messages** for the moderation commands, and **Connect** and **Speak** for the radio. If AbbyBot is already in your server, give these permissions to her role, and place that role above the ones she should hand out.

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
| `ALERTS_WEBHOOK_URL` | no | Webhook of a private Discord channel for the [alerts](#alerts). Whoever has it can write in the channel: treat it like a password. |
| `ALERTS_LANGUAGE` | no | Language of the alerts: `en` (default) or `es`. |
| `DATABASE_URL` | yes | PostgreSQL URL, must start with `postgresql+asyncpg://`. |
| `TEST_DATABASE_URL` | no | Enables the database tests. Each test runs in a transaction that is rolled back. |
| `REDIS_URL` | for `/image` and the dashboard | Redis used for the job queue, dashboard sessions, cached Discord data and settings changes. |
| `S3_ENDPOINT_URL`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET`, `S3_REGION` | for `/image` | S3-compatible storage. To use AWS S3, leave `S3_ENDPOINT_URL` empty and set the region of the bucket (default `us-east-1`). |
| `RADIO_MAX_SERVERS` | no | Servers that can listen to `/radio` at the same time (default 25, 0 turns it off). Each one uses about 100 kbit/s of upload; each station is downloaded and encoded only once. |
| `LOG_LEVEL` | no | `DEBUG`, `INFO` (default), `WARNING`... |

If Redis or the storage cannot be reached at startup, the bot still runs: `/image` is disabled, and without Redis dashboard changes take up to 5 minutes to apply.

## Development

### Requirements

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (it installs the right Python by itself)
- PostgreSQL 16 or newer, installed locally or through Docker
- Docker, for Redis and S3 storage (or a local Redis)
- Node.js 22 or newer, for the dashboard interface
- ffmpeg, for `/radio` (without it, the rest of the bot works)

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

### Internal panel

`/admin` on the website shows how AbbyBot is doing, the servers she is in, the errors and how much each command is used. Entering takes two steps: signing in with Discord as someone on the list, and then a password. The list is only managed from the terminal:

```bash
uv run abbybot-admin add      # asks for the Discord user ID, an email and a password
uv run abbybot-admin list
uv run abbybot-admin remove
```

To copy a user ID, turn on *Settings → Advanced → Developer Mode* in Discord and right-click the user. Run `add` again with the same ID to change the email or the password. The panel locks itself after two hours, and after five wrong passwords it waits 15 minutes. On a server with systemd, use `deploy/admin.sh` instead.

When a command fails, AbbyBot gives the user a code of six characters. Search for it in *Errors* to see what happened. The same error always has the same code, so it says which error it was, not whose. Exception messages are left out because they may carry personal data: the full text is only in the logs of the service.

From *Servers*, AbbyBot can be removed from a server or the server can be blocked, always with a reason that stays in *History* together with who did it. If a blocked server adds her again, she leaves at once. When the bot is off, she leaves a blocked server on her next start.

### Alerts

The website can write in a private Discord channel when:

- the bot, the worker, PostgreSQL, Redis or the storage do not answer for about three minutes, and when they work again;
- there is a new error, or one that comes back after a day without it.

In Discord, open the settings of the channel, then *Integrations → Webhooks → New Webhook → Copy Webhook URL*. Set it as `ALERTS_WEBHOOK_URL`, restart the website and press *Send a test* in `/admin/jobs`. The alerts never say who was involved or in which server.

They do not need the bot to be running, but they do need the website: if the whole machine is down, nobody is told. For that, use an external monitor that visits the website.

### Clean-up of old data

The worker deletes what is no longer needed every day at 04:17 (in the time zone of the machine) and each time it starts: servers that removed AbbyBot more than 30 days ago with all their data, users who no longer share a server with her, image jobs older than a day, errors that have not happened for 30 days and command counts and history of the internal panel older than a year. Blocked servers stay blocked. Without a running worker nothing is deleted.

### Changing the commands

The website lists the commands from a file generated from the bot's code. After adding or changing one:

```bash
uv run python -m abbybot_bot.catalogue
```

A test fails if you forget.

### Adding radio stations

The stations of `/radio` are in `STATIONS`, in `discord-abbybot/src/abbybot_bot/radio.py`. That a stream is public does not mean that it may be played by a bot: check the terms of the station, or ask, before adding it. Discord allows up to 25.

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

## Server with systemd

AbbyBot runs as system services on a Debian or Ubuntu server, behind Apache. Everything it needs is in [`deploy/`](../deploy):

| Unit | What it runs |
|---|---|
| `abbybot-migrate` | Migrations and seed, once, before the rest |
| `abbybot-bot` | The Discord bot |
| `abbybot-worker` | The background worker |
| `abbybot-api` | The website and the dashboard API, on `127.0.0.1:8000` |
| `abbybot.target` | All of the above together |

The project lives in `/var/www/abbybotproject.com` and its settings in `/etc/abbybot/abbybot.env`. Both paths, the user and the domain are written in the files of `deploy/`: change them there to use others.

### 1. Requirements

Apache, Redis, git and curl, plus:

```bash
# PostgreSQL 16 or newer (check with: apt policy postgresql). If your system has an older one,
# use the packages of https://www.postgresql.org/download/linux/
sudo apt install postgresql

# For /radio
sudo apt install ffmpeg

# uv, for every user. It downloads the right Python by itself.
curl -LsSf https://astral.sh/uv/install.sh | sudo env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh

node --version   # 22.12 or newer, for every user (not through nvm): https://nodejs.org/en/download
```

### 2. User, code and database

```bash
sudo adduser --system --group --home /var/lib/abbybot abbybot

# The folder must be empty. Only abbybot can read it: Apache does not need to.
sudo install -d -o abbybot -g abbybot -m 750 /var/www/abbybotproject.com
sudo -H -u abbybot git clone https://github.com/AbbyBot/Discord-AbbyBot.git /var/www/abbybotproject.com

sudo -u postgres createuser --pwprompt abbybot
sudo -u postgres createdb --owner abbybot abbybot
```

### 3. Storage

Use a **private** S3 bucket: it holds the pictures people send to `/image` while they are processed, under `images/`. If your current bucket is public, create another one. The access key needs these permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow", "Action": "s3:ListBucket", "Resource": "arn:aws:s3:::YOUR_BUCKET" },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::YOUR_BUCKET/images/*"
    }
  ]
}
```

### 4. Settings

```bash
sudo install -d -m 755 /etc/abbybot
sudo install -m 640 -g abbybot /var/www/abbybotproject.com/deploy/abbybot.env.example /etc/abbybot/abbybot.env
sudo nano /etc/abbybot/abbybot.env
```

If other applications use the same Redis, give AbbyBot a database number of her own in `REDIS_URL`. `redis-cli info keyspace` lists the ones that have data.

### 5. Start

```bash
sudo /var/www/abbybotproject.com/deploy/deploy.sh
```

This installs the packages, builds the website, installs the units, applies the migrations and starts everything, now and every time the server boots.

### 6. Apache and HTTPS

The domain must already point to the server.

```bash
sudo a2enmod proxy proxy_http rewrite
sudo cp /var/www/abbybotproject.com/deploy/apache/abbybotproject.com.conf /etc/apache2/sites-available/
sudo a2ensite abbybotproject.com
sudo apachectl configtest && sudo systemctl reload apache2

sudo apt install certbot python3-certbot-apache
sudo certbot --apache -d abbybotproject.com -d www.abbybotproject.com
```

Certbot writes the HTTPS site next to this one, so do not copy the file again on updates. Finally, add `https://abbybotproject.com/api/auth/callback` to the redirects in the Developer Portal.

### Everyday use

```bash
sudo /var/www/abbybotproject.com/deploy/deploy.sh   # update to the latest version
systemctl status 'abbybot*'                         # how is everything?
sudo journalctl -u abbybot-bot -f                   # follow the logs of one service
sudo journalctl -u 'abbybot*' --since today         # or of all of them
sudo systemctl restart abbybot.target               # after changing the settings
sudo systemctl stop abbybot.target                  # stop everything
sudo /var/www/abbybotproject.com/deploy/admin.sh add # give someone access to /admin
sudo -u postgres pg_dump -Fc abbybot > abbybot.dump # back up the database
```
