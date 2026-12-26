"""The people who may enter the internal panel, and their passwords.

It is a second step: they have already proved who they are by signing in with Discord.
"""

import asyncio
import hashlib
from dataclasses import dataclass
from datetime import datetime

from abbybot_core.db import Database
from abbybot_core.db.models import Admin
from abbybot_core.passwords import hash_password, verify_password
from abbybot_core.repositories.admins import AdminRepository


@dataclass(frozen=True, slots=True)
class AdminAccount:
    user_id: int
    email: str
    # Changes with the password, to end what was opened with the previous one.
    stamp: str
    last_login_at: datetime | None

    @classmethod
    def of(cls, row: Admin) -> "AdminAccount":
        stamp = hashlib.sha256(row.password_hash.encode()).hexdigest()
        return cls(row.user_id, row.email, stamp, row.last_login_at)


class AdminService:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def get(self, user_id: int) -> AdminAccount | None:
        async with self._database.session() as session:
            row = await AdminRepository(session).get(user_id)
            return None if row is None else AdminAccount.of(row)

    async def all(self) -> list[AdminAccount]:
        async with self._database.session() as session:
            return [AdminAccount.of(row) for row in await AdminRepository(session).all()]

    async def save(self, user_id: int, email: str, password: str) -> None:
        """Create the account, or replace its email and password."""
        password_hash = await asyncio.to_thread(hash_password, password)
        async with self._database.session() as session:
            await AdminRepository(session).save(user_id, email, password_hash)

    async def remove(self, user_id: int) -> bool:
        async with self._database.session() as session:
            return await AdminRepository(session).remove(user_id)

    async def check_password(self, user_id: int, password: str) -> bool:
        async with self._database.session() as session:
            row = await AdminRepository(session).get(user_id)
            stored = None if row is None else row.password_hash
        if stored is None or not await asyncio.to_thread(verify_password, password, stored):
            return False
        async with self._database.session() as session:
            await AdminRepository(session).logged_in(user_id)
        return True
