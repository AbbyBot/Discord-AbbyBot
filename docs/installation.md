# Installation (Development)

## Requirements

- Python 3.10 or newer
- A MySQL server

## 1. Configure the environment variables

AbbyBot reads its settings from a `.env` file in the `discord-abbybot/` directory. Copy the template and fill it in:

```bash
cp discord-abbybot/.env.example discord-abbybot/.env
```

| **Variable**   | **Description**                                                                 |
|----------------|---------------------------------------------------------------------------------|
| `BOT_TOKEN`    | The token provided by Discord for your bot (keep this secret).                  |
| `DB_HOST`      | The database host (e.g., `localhost`, without port).                            |
| `DB_USER`      | Username for your database connection.                                          |
| `DB_PASSWORD`  | Password for your database connection.                                          |
| `DB_NAME`      | The name of the schema to be used by AbbyBot.                                   |
| `EMOJIS`       | Comma-separated Discord emojis used randomly by AbbyBot. Example: `<:emoji_name:id>` |

## 2. Create the database

Connect to your MySQL server with the same credentials as in `.env`, using any client (MySQL Workbench, phpMyAdmin, DBeaver, the `mysql` CLI...).

The SQL scripts live in the `database/` directory:

```plaintext
database/
├── schema/
│   └── abbybot.sql              # creates the tables
└── seed/
    ├── abbybot_event_messages.sql
    ├── abbybot_help.sql
    └── abbybot_tell_story.sql   # initial data
```

1. Run `database/schema/abbybot.sql` to create the tables.
2. Run **all** the scripts in `database/seed/` (in any order) to insert the initial data. Run them only once: the tables are auto-incrementing, so running them again creates duplicate rows.

With the `mysql` CLI:

```bash
mysql -u <user> -p <db_name> < database/schema/abbybot.sql
for f in database/seed/*.sql; do mysql -u <user> -p <db_name> < "$f"; done
```

## 3. Create the virtual environment and install dependencies

From the repository root:

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r discord-abbybot/requirements.txt
```

## 4. Run AbbyBot

```bash
cd discord-abbybot
python Abby-bot.py
```
