# <p align="center">Discord AbbyBot</p>

<p style="text-align: center;"><strong>Entertainment, Administration, Multilingual, Storytelling, A charismatic survivor girl.</strong></p>
<div align="center">

powered by

![image](https://img.shields.io/badge/Discord.py-7289DA?style=for-the-badge&logo=discord&logoColor=white)
![image](https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white)
![image](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![image](https://img.shields.io/badge/SQLAlchemy-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![image](https://img.shields.io/badge/Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white)
![image](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![image](https://img.shields.io/badge/Krita-203759?style=for-the-badge&logo=krita&logoColor=red)
</div>

AbbyBot is a multi-purpose Discord application, mainly dedicated to entertainment and server administration.

<p align="center">AbbyBot plays Abigail "Abby" Monroe as a character, a character designed by 'AstronautMarkus', every action she takes will try to imitate the personality of this fictional character.</p>

## Overview

AbbyBot is a self-sufficient Discord application for the management and entertainment of servers through slash commands. Every text she shows is available in **English** and **Spanish**, per server.

## Features

- **Slash commands** for everything, with names and descriptions translated to the user's Discord language.
- **Events:** AbbyBot reacts when she is mentioned (her mood changes if you keep pinging her) and sometimes when a message is deleted.
- **Website:** the public pages (features, commands, live status, community and policies) and the dashboard live in the same web application, in English and Spanish.
- **Dashboard:** server administrators sign in with Discord to configure welcome and goodbye messages, automatic roles, logs (moderation, members, messages, server changes, voice), the language and AbbyBot's reactions, or to remove her from the server.
- **Internal panel:** the people who run AbbyBot see her services, servers, errors and command counts at `/admin`, behind Discord and a password. It never shows members or who did something.
- **Moderation:** warnings with automatic penalties, timeouts, kicks, bans and bulk deletion. The rules are set in the dashboard.
- **Birthdays:** each person sets their own, with a command or in their dashboard profile, and AbbyBot congratulates them in the servers that turned it on.
- **Image effects:** `/image` applies an effect (grayscale, invert, sepia, blur, pixelate) to a picture, processed by a background worker.
- **Radio:** `/radio` plays a station in a voice channel. AbbyBot leaves by herself when nobody is listening.
- **Servers only:** AbbyBot answers private messages with a link to add her to a server. The only command that works there is `/privacy`.
- **Privacy first:** `/privacy leave` deletes what AbbyBot stores about a user and stops every command and reaction that involves them, in every server, until they opt back in. The only exception is moderation: a server's moderation log (bans, kicks, timeouts, warnings) and the warnings it gave them. Message logs never include the text of a message.

| Command | Who | What it does |
|---|---|---|
| `/help` | everyone | Lists the commands. |
| `/ping` | everyone | Shows the bot latency. |
| `/code` | everyone | Posts a formatted code block from a form. |
| `/rockpaperscissors` | everyone | Plays rock, paper, scissors with AbbyBot. |
| `/anime`, `/manga`, `/character` | everyone | Looks them up on AniList. |
| `/animal` | everyone | Shows a random photo of a cat or a dog. |
| `/react` | everyone | Reacts with an anime GIF, alone or to someone. |
| `/weather` | everyone | Shows the weather of a city. |
| `/radio play \| stop \| now` | everyone | Plays a radio station in your voice channel. While people are listening, only they can change it or turn it off. |
| `/warn`, `/warnings`, `/unwarn`, `/timeout`, `/untimeout`, `/kick`, `/ban`, `/unban`, `/clear` | moderators | Moderation. Each command is for whoever has its Discord permission. |
| `/birthday set \| remove \| upcoming` | everyone | Your birthday, and the next ones of the server. |
| `/language info` | everyone | Shows AbbyBot's language in the server. |
| `/language set` | administrators | Changes it, like the dashboard. |
| `/image` | everyone | Applies an effect to an attached picture. |
| `/privacy status \| leave \| join` | everyone | Manages your data participation. |
| `@AbbyBot sync [global\|clear]` | bot owner | Repairs the slash commands, which are published by themselves. |

## Architecture

A modular monolith in a [uv](https://docs.astral.sh/uv/) workspace. The Discord bot is a thin client on top of a shared core; heavy work runs in a separate worker.

```plaintext
Discord ──▶ bot (discord.py) ──▶ abbybot_core services ──▶ PostgreSQL
                    │                                   └─▶ S3 storage (images)
                    └── enqueue job ──▶ Redis ──▶ worker (Pillow)

Browser ──▶ api (FastAPI) + web (React) ──▶ abbybot_core services ──▶ PostgreSQL
                    └── "settings changed" ──▶ Redis ──▶ bot
```

```plaintext
.
├── core/              # abbybot-core: models, repositories, services, i18n, seed data
├── discord-abbybot/   # abbybot-bot: Discord client (cogs, UI helpers, assets)
├── worker/            # abbybot-worker: background jobs (image processing)
├── api/               # abbybot-api: dashboard API (Discord login, server settings)
├── web/               # Public website and dashboard interface (React + Vite + TypeScript)
├── database/
│   └── migrations/    # Alembic migrations
├── deploy/            # Production server: systemd units, Apache site and deploy script
├── docs/              # Installation guide and refactor plan
├── Dockerfile         # Images for the bot, the worker and the dashboard (build targets)
└── docker-compose.yml # Local infrastructure and the full stack
```

## Installation

See [docs/installation.md](docs/installation.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).
