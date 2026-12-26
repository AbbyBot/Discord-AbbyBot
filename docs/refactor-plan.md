# AbbyBot Refactor Plan

> Internal working document. Branch: `refactor`.
>
> **Goal:** turn AbbyBot from a single script with copy-pasted cogs into a **modular monorepo**. A shared `core` package holds the domain logic and the data access. The Discord bot, a background worker and, later, a web API (for the dashboard) are thin applications built on top of `core`.
>
> **Language scope:** every piece of code, identifier, comment, log message and doc is in **English**. The bot is **bilingual (English / Spanish)** for end users. All user-facing text lives in translation files, never in Python code.

---

## 1. Decisions

| Topic | Decision | Why |
|-------|----------|-----|
| Repository layout | Monorepo: `core/` + `discord-abbybot/` + `worker/` (+ `api/` later) | One codebase, shared logic, each app deployable and scalable on its own |
| Architecture | Modular monolith now; the bot calls `core.services` in-process | Simple to deploy, no extra network hop. A separate API can be added later without touching the cogs |
| Database | **PostgreSQL** (was MySQL) | `asyncpg` is the best async driver, native `ON CONFLICT` upserts, JSONB for per-guild settings. No production data needs to be kept, so switching costs almost nothing |
| ORM | **SQLAlchemy 2.0 (async) + asyncpg**, required everywhere | Typed models, no hand-written SQL, async sessions |
| Migrations | **Alembic** | Replaces the hand-run `.sql` files and the destructive `DROP TABLE` script |
| Seed data | Idempotent seed command in `core` | Running it twice must not duplicate rows |
| Heavy work (image processing) | **Background worker** fed by a Redis queue (`arq`) | CPU-bound work must never block the bot's event loop. Workers scale independently |
| Files | `Storage` interface: S3-compatible (SeaweedFS locally, since MinIO stopped publishing community images; S3/R2 in production) | Local disk does not work with more than one node |
| Cache | `Cache` interface: in-memory first, Redis when running more than one node | Bot processes stay stateless |
| i18n | JSON files per locale (`en.json`, `es.json`) + `t(key, locale, **kwargs)` with English fallback | Adding a language means adding a file and a DB row, with no code changes |
| Discord client | `commands.AutoShardedBot` | Discord requires sharding past 2,500 guilds. This handles it with no code changes |
| Python tooling | Python 3.12, **uv workspace**, `ruff`, `pytest`, `mypy` (gradually) | A single lockfile shared by all packages, with fast installs |
| Local environment | `docker-compose.yml`: postgres, redis, s3 (SeaweedFS), bot, worker | One command to run the whole stack |
| Prefix commands | Removed (slash commands only) | They are unused. The `prefix` column and `intents.all()` go away |

---

## 2. Target architecture

```
Discord-AbbyBot/
├── pyproject.toml                 # uv workspace root
├── docker-compose.yml
├── .env.example
│
├── core/                          # package: abbybot_core
│   └── src/abbybot_core/
│       ├── config.py              # Settings (pydantic-settings), validated once
│       ├── logging.py
│       ├── db/
│       │   ├── engine.py          # async engine + session factory
│       │   ├── base.py            # DeclarativeBase, common mixins (timestamps)
│       │   └── models/            # Guild, Member, Language, EventMessage, HelpEntry, MentionCounter
│       ├── repositories/          # The only layer that touches the session/ORM
│       ├── services/              # Business rules, pure and testable, with no Discord imports
│       │   ├── guilds.py          # registration, settings, language, events toggle
│       │   ├── members.py         # bulk sync, join/leave
│       │   ├── mentions.py        # mood (normal/angry/forgive) + counter decay
│       │   ├── games.py           # rock-paper-scissors rules
│       │   └── images.py          # enqueue image jobs, fetch results
│       ├── i18n/
│       │   ├── __init__.py        # t(), Locale enum, fallback
│       │   └── locales/{en,es}.json
│       ├── cache.py               # Cache protocol: MemoryCache, RedisCache
│       ├── storage.py             # Storage protocol: S3Storage (MinIO/S3/R2)
│       ├── queue.py               # enqueue helpers (arq)
│       └── seed.py                # `python -m abbybot_core.seed`
│
├── discord-abbybot/               # package: abbybot_bot (Discord-only glue)
│   └── src/abbybot_bot/
│       ├── __main__.py            # `python -m abbybot_bot`
│       ├── bot.py                 # AbbyBot(AutoShardedBot): setup_hook, extensions, shutdown
│       ├── ui/
│       │   ├── embeds.py          # abby_embed(): brand color and style in one place
│       │   ├── checks.py          # @admin_only, @guild_only (translated errors)
│       │   ├── context.py         # resolve the guild locale/settings for an interaction
│       │   └── errors.py          # global app-command error handler
│       ├── cogs/
│       │   ├── general.py         # /ping, /help, /code
│       │   ├── fun.py             # /rockpaperscissors
│       │   ├── admin.py           # /set_language, /events_control
│       │   ├── images.py          # image commands (enqueue + reply)
│       │   ├── mentions.py        # on_message listener
│       │   ├── deleted_messages.py
│       │   └── guild_sync.py      # on_ready initial sync, guild/member join/leave/update
│       └── assets/images/
│
├── worker/                        # package: abbybot_worker
│   └── src/abbybot_worker/
│       ├── main.py                # arq WorkerSettings
│       └── jobs/images.py         # Pillow processing → Storage → result
│
├── api/                           # FUTURE: FastAPI for the web dashboard, imports abbybot_core
│
├── database/
│   └── migrations/                # Alembic (env.py + versions/)
│
├── tests/                         # per-package test folders
└── docs/
```

### Rules

1. **Dependency direction:** `bot` / `worker` / `api` → `core`. `core` never imports `discord`.
2. **Cogs are thin:** they parse the interaction, call a service, translate the result and reply. No ORM or SQL in cogs.
3. **Services own the rules, repositories own persistence.** Services receive plain IDs and values, not Discord objects, so the future API can reuse them as they are.
4. **No user-facing strings in Python.** Everything goes through `t()`. A test checks that every key exists in every locale.
5. **Stateless processes:** guild settings are read through `Cache`, files through `Storage`, and heavy work goes through the queue.
6. **One session per unit of work** (one per command or event). No global connections.
7. **Async ORM rule:** no lazy loading. Relationships are loaded explicitly (`selectinload`) or not used.

### What a command looks like after the refactor

```python
# discord-abbybot/src/abbybot_bot/cogs/admin.py
@app_commands.command(name="set_language", description="Set AbbyBot's language for this server.")
@app_commands.choices(language=LOCALE_CHOICES)
@guild_only()
@admin_only()
async def set_language(self, interaction: discord.Interaction, language: str) -> None:
    locale = await self.services.guilds.set_locale(interaction.guild_id, Locale(language))
    await interaction.response.send_message(t("admin.language_set", locale))
```

Today this command is about 50 lines and anyone can change the language (B1).

---

## 3. Current state: findings

### 3.1 Bugs

| # | Where | Problem | Impact |
|---|-------|---------|--------|
| B1 | `chat_commands/Set_language.py:34-42` | Runs the `UPDATE` **before** the admin check | Any user can change the server language |
| B2 | `event_codes/Deleted_messages.py:26` | Sends `"Debug: mensaje eliminado"` on 20% of deleted messages and prints the roll | Debug spam in production channels |
| B3 | `Abby-bot.py:20-26` | One global MySQL connection, opened at import and never renewed | "MySQL server has gone away" after `wait_timeout` |
| B4 | `Abby-bot.py:165-174` | Cogs are loaded and commands synced inside `on_ready`, which fires again on every reconnect | `Cog already loaded` errors and repeated syncs (rate limits) |
| B5 | `chat_commands/Ping.py:52` | No `result is None` check | Crash in unregistered guilds |
| B6 | `Ping.py`, `Events_control.py`, `Set_language.py` | No reply when the language is neither 1 nor 2 | Interaction fails ("The application did not respond") |
| B7 | `chat_commands/Ping.py:24` | The "random" emoji is chosen once at import | Always the same emoji until restart |
| B8 | `chat_commands/Ping.py:114` | `setup()` registers `Help` instead of `Ping` | Breaks if loaded as an extension |
| B9 | `event_codes/Abby_mentions.py:26` | `message.guild.id` with no DM check | Crash when the bot is mentioned in a DM |
| B10 | `Abby-bot.py:82,87` | `guild.owner.id`, but `guild.owner` can be `None` | Crash when registering some guilds |
| B11 | `TellHistory.py`, `Events_control.py:53-57` | Some return paths never close the connection | Connection leaks |
| B12 | `chat_commands/Events_control.py:15,20` | The handler is named `set_language` and its description says "Set the language for this server." | Wrong description shown in Discord |
| B13 | `database/seed/abbybot_help.sql` | Documents `/tell_story`, but the command is `/tell_history`. `/rockpaperscissors` and `/events_control` are missing | `/help` shows wrong information |
| B14 | `database/seed/abbybot_tell_story.sql` | Inserts empty (`''`) "About Her" dialogues | `/tell_history` can reply with an empty embed |
| B15 | `database/seed/*.sql` | Hardcoded `abbybot.` schema prefix | Fails when `DB_NAME` is not `abbybot` |
| B16 | `Abby-bot.py:190` | `on_close` is not a discord.py event | The DB connection is never closed |

### 3.2 Design problems

- **Copy-paste everywhere.** Seven files repeat `load_dotenv()`, open a DB connection, check that the guild is registered, read the language and close the connection.
- **i18n through `if language_id == 1 / 2`** spread across every file. Rock-paper-scissors is English-only.
- **Magic numbers:** language IDs 1/2, event types 1/2/3, the brand color `(145, 61, 33)` repeated, mention thresholds 3 and 7.
- **Blocking I/O inside async handlers** (`mysql.connector`): every query freezes the whole bot.
- **Business logic mixed with Discord calls**, so nothing can be tested.
- **Member sync is N×(SELECT + INSERT/UPDATE + COMMIT)** in `on_ready`: about 10k round-trips for a 5k-member guild.
- **No live updates:** no `on_member_join`, `on_member_remove` or `on_guild_remove`. Member state only gets fixed on restart.
- **Scheduled restart via `os.execv`** (commented out). It works around B3 and is no longer needed once connections are pooled.
- **`intents.all()`** and an unused command prefix.
- **`print` instead of `logging`.**
- **Inconsistent naming:** `Abby-bot.py` (cannot be imported), `Deleted_Messages`, `Abby_mentions`, `tell_history` vs `tell_story`.
- **Dependencies:** both `discord` and `discord.py` are installed, versions are old, `sqlite3` is imported but unused, there is no lockfile.
- **`mention_counter.last_mention`** is stored but never used, so the counter never decays.
- **`dashboard`** has no `UNIQUE (guild_id, user_id)`.
- No tests, no linter, no CI.

---

## 4. Data model (first pass)

The data model is redesigned from scratch, since no production data needs to be kept. Tables are named in the plural with `snake_case`. Discord IDs are `BIGINT`.

| Model | Key fields | Notes |
|-------|------------|-------|
| `Language` | `code` (PK, `"en"`, `"es"`), `name` | Natural key instead of an auto-increment ID: no more magic `1`/`2` |
| `Guild` | `id` (Discord ID, PK), `name`, `owner_id`, `member_count`, `locale` → `Language.code`, `events_enabled`, `settings` (JSONB), `joined_at`, `left_at` | Replaces `server_settings`. `left_at` replaces deleting the row |
| `User` | `id` (Discord ID, PK), `username`, `birthday`, `participates`, `opted_out_at` | Global, guild-independent. Participation is **opt-out**: when a user opts out, everything about them is erased except this row (ID + flag), and every feature ignores them |
| `Member` | PK (`guild_id` → `guilds`, `user_id` → `users`), `display_name`, `joined_at`, `is_active` | Many-to-many link between users and guilds; replaces `dashboard`. Only guild-specific data. Only participating users have memberships |
| `MentionCounter` | PK (`guild_id` → `guilds`, `user_id` → `users`), `count`, `last_mention_at` | Decay: reset when `last_mention_at` is older than N minutes |
| `EventMessage` | `id`, `type` (enum: `mention_normal`, `mention_angry`, `mention_forgive`, `message_deleted`), `locale`, `message` | The enum replaces the `type_event_message` table |
| `HelpEntry` | — | **Dropped**: `/help` is generated from the registered app commands plus i18n descriptions, so it can never get out of date (fixes B13) |
| `ImageJob` | `id` (UUID), `guild_id`, `user_id`, `kind`, `status`, `input_key`, `output_key`, `error`, timestamps | Tracks worker jobs |

---

## 5. Phases

Every phase leaves the bot runnable and ends in its own commit or PR.

### Phase 0: Tooling and monorepo skeleton
- [x] Root `pyproject.toml` as a uv workspace with members `core`, `discord-abbybot`, `worker`.
- [x] Each package gets its own `pyproject.toml` with a `src/` layout. Drop the old `requirements.txt` (keep only `discord.py`, not `discord`).
- [x] `ruff` (lint + format), `pytest` and `mypy` configured at the root.
- [x] `docker-compose.yml` with postgres, redis and S3 storage (bot and worker are added later).
- [x] Root `.env.example` covering every service.

### Phase 1: Core foundations
- [x] `config.py` with `pydantic-settings`: fails fast with a clear message when a variable is missing.
- [x] `logging.py`: structured logging, configured once.
- [x] `db/engine.py` and `db/base.py`: async engine, session factory, timestamp mixin.
- [x] Models from section 4.
- [x] Alembic setup in `database/migrations/` and the first migration.
- [x] `seed.py`: idempotent seeding of languages, dialogues and event messages, ported from the old SQL with B14 and B15 fixed.
- [x] `i18n/`: `t()`, the `Locale` enum, English fallback, `en.json` and `es.json`.
- [x] `cache.py` (`MemoryCache`) and `storage.py` (`S3Storage`) protocols.

### Phase 2: Repositories and services
- [x] Repositories for every model.
- [x] Services: `guilds`, `members` (bulk upsert with `ON CONFLICT`), `mentions` (mood + decay), `dialogues`, `games`.
- [x] Unit tests for the pure services (`games`, `mentions`) and an i18n key-coverage test.

### Phase 3: Bot shell
- [x] `AbbyBot(AutoShardedBot)`: creates the services in `setup_hook`, loads cogs as extensions, disposes the engine in `close()` (fixes B3, B4, B16).
- [x] Minimal intents: `guilds`, `members`, `guild_messages` (`message_content` only if needed).
- [x] Command sync policy: published globally at startup, only when they changed (`commands_sync.py`).
- [x] `ui/`: `abby_embed`, `@admin_only`, `@guild_only`, guild context resolver, global error handler (fixes B5, B6).
- [x] Remove `schedule` and the restart hack.

### Phase 4: Port the features (one cog per commit)
- [x] `guild_sync`: initial sync once per process, plus `on_guild_join`, `on_guild_remove`, `on_member_join`, `on_member_remove` and `on_member_update`. Use `guild.owner_id` (fixes B10).
- [x] `/code`: escape backticks in the input and respect the 2,000-character limit.
- [x] `/ping`: pick the emoji per call (B7), reply through `followup`. Decide whether to keep the fake "estimated ping" or show only the real latency.
- [x] `/help`: generated from the command tree and i18n.
- [x] `/rockpaperscissors`: win table in `services/games.py` instead of nine branches. Translated.
- [x] `/tell_history`: service + empty-result handling. Later removed, together with its dialogue tables and content.
- [x] `/set_language`, `/events_control`: `@admin_only` (fixes B1, B12).
- [x] Mentions listener: `guild_only` (B9), mood and decay from the service.
- [x] Deleted messages: drop the debug output (B2). Replies come from `EventMessage` of type `message_deleted`, gated by `events_enabled`.
- [x] Delete `chat_commands/`, `event_codes/`, `Abby-bot.py` and the old `database/schema` and `database/seed`.

### Phase 5: Worker and image processing
- [x] `worker/` with `arq` and Pillow. Jobs read their input from `Storage`, write their output to `Storage` and update `ImageJob`.
- [x] `services/images.py`: validate the input (type, size), upload it, enqueue the job, return the job ID.
- [x] Bot `images` cog: accepts an attachment, enqueues the job and edits the reply when the job finishes (by polling the job status or through Redis pub/sub).
- [x] Limits: max file size, per-user cooldown, job timeout.
- [x] Add `bot` and `worker` services to `docker-compose.yml`.

### Phase 6: Quality and delivery
- [x] Repository tests against a real Postgres (a Postgres service in CI, rolled-back transactions locally).
- [x] GitHub Actions: `ruff`, `mypy`, `pytest`.
- [x] Dockerfiles for the bot and the worker.
- [x] Rewrite `docs/installation.md` and the README for the new stack.

### Phase 7: Later
- [x] `api/` (FastAPI) and `web/` (React) dashboard on top of `abbybot_core`, with Discord OAuth2 login. It replaces `/set_language` and `/events_control`.
- [ ] Swap `MemoryCache` for `RedisCache` when running more than one bot process.
- [ ] Multi-process sharding (clustering) only if the bot gets near ~100k guilds.
- [x] Event modules: welcome, goodbye, automatic roles and logs, one channel per category (`guilds.settings`, see `abbybot_core.guild_config`).
- [ ] Public website.

### Phase 8: Solid ground for new commands
- [x] `core/external.py`: one client for third-party APIs, with cache, timeout, rate limits and a pause when a service is down. Cogs get theirs with `bot.external_api(...)`.
- [x] A usage limit for every command, per user.
- [x] Raids and mass actions: logs are grouped, greetings are summed up (`ui/bursts.py`).
- [x] Dashboard: "send a test" for greetings and logs (`core/samples.py`), failed deliveries under *Needs attention* (`core/deliveries.py`), change history (`settings_changes`).
- [x] Daily clean-up in the worker (`services/maintenance.py`): guilds left 30 days ago, users without guilds, image jobs. Bot status in the dashboard, Docker health check and a watchdog for freezes (`heartbeat.py`).
- [x] Commands that use third-party APIs (`core/sources/`): `/anime`, `/manga`, `/character`, `/animal`, `/react` and `/weather`.
- [x] Dashboard: remove AbbyBot from a server, with a goodbye message and an optional reason (`core/departures.py`).
- [x] Moderation commands (`cogs/moderation.py`), with their rules and the latest warnings in the dashboard.
- [x] Birthdays (`services/birthdays.py`, `cogs/birthdays.py`) and a personal profile page in the dashboard, with the birthday and the privacy choice.
- [x] Public website (`web/src/site`), replacing the old Flask one: features, commands, status, community and policies.

---

## 6. Order and risks

1. **Hotfix on `main` first:** B1 (permission check) and B2 (debug message). Each is a couple of lines and affects users today.
2. Phases 0 → 1 → 2 → 3 run in order. Phase 4 is done cog by cog, with each cog tested on a dev server. Phase 5 can start once Phase 3 is done.

**Risks**
- **Async ORM pitfalls** (lazy loading, sessions shared across tasks). Mitigation: rule 7, one session per unit of work, and repository tests.
- **Scope creep:** the dashboard and API are explicitly out of scope until Phase 7.
