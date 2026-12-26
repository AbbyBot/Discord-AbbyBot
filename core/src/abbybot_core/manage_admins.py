"""``abbybot-admin``: who may enter the internal panel (/admin on the website).

abbybot-admin add      asks for the Discord ID, the email and the password
abbybot-admin list
abbybot-admin remove

``add`` with an existing ID changes its email and password. Both that and ``remove`` end the
sessions that person had open in the panel.
"""

import argparse
import asyncio
import re
import sys
from collections.abc import Callable
from getpass import getpass

from pydantic import ValidationError

from abbybot_core.config import get_core_settings
from abbybot_core.db import Database
from abbybot_core.db.schema import require_current_schema
from abbybot_core.services.admins import AdminService

MIN_PASSWORD, MAX_PASSWORD = 12, 128
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def parse_user_id(text: str) -> int:
    if not re.fullmatch(r"[0-9]{17,20}", text) or int(text) >= 2**63:
        raise ValueError(
            "That is not a Discord user ID. Turn on Developer Mode in Discord, right-click the "
            "user and choose Copy User ID."
        )
    return int(text)


def parse_email(text: str) -> str:
    if len(text) > 254 or not _EMAIL.fullmatch(text):
        raise ValueError("That does not look like an email address.")
    return text


def parse_password(text: str) -> str:
    if not MIN_PASSWORD <= len(text) <= MAX_PASSWORD:
        raise ValueError(f"Use between {MIN_PASSWORD} and {MAX_PASSWORD} characters.")
    return text


def _ask[T](question: str, parse: Callable[[str], T]) -> T:
    while True:
        try:
            return parse(input(question).strip())
        except ValueError as error:
            print(f"  {error}")


def _confirm(question: str) -> bool:
    return input(f"{question} [y/N] ").strip().lower() in {"y", "yes"}


def _ask_password() -> str:
    while True:
        try:
            password = parse_password(getpass("Password (not shown): "))
        except ValueError as error:
            print(f"  {error}")
            continue
        if getpass("Repeat the password: ") == password:
            return password
        print("  They are not the same.")


async def _add(admins: AdminService) -> None:
    user_id = _ask("Discord user ID: ", parse_user_id)
    if await admins.get(user_id) is not None and not _confirm(
        "That user already has access. Change the email and password?"
    ):
        print("Nothing changed.")
        return
    email = _ask("Email: ", parse_email)
    await admins.save(user_id, email, _ask_password())
    print(f"Done. {user_id} can enter the panel at /admin.")


async def _list(admins: AdminService) -> None:
    accounts = await admins.all()
    for account in accounts:
        seen = f"{account.last_login_at:%Y-%m-%d %H:%M %Z}" if account.last_login_at else "never"
        print(f"{account.user_id:<20}  {account.email:<32}  last entered: {seen}")
    if not accounts:
        print("Nobody has access yet: abbybot-admin add")


async def _remove(admins: AdminService) -> None:
    user_id = _ask("Discord user ID: ", parse_user_id)
    removed = await admins.remove(user_id)
    print(f"{user_id} can no longer enter." if removed else "That user had no access.")


COMMANDS = {"add": _add, "list": _list, "remove": _remove}


async def _run(command: str, url: str) -> None:
    database = Database.connect(url)
    try:
        await COMMANDS[command](AdminService(database))
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="abbybot-admin", description="Who may enter the internal panel."
    )
    parser.add_argument("command", choices=COMMANDS)
    command: str = parser.parse_args().command
    try:
        url = get_core_settings().database_url
    except ValidationError as error:
        sys.exit(f"Invalid configuration (check your .env):\n{error}")
    require_current_schema(url)
    try:
        asyncio.run(_run(command, url))
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nCancelled.")


if __name__ == "__main__":
    main()
