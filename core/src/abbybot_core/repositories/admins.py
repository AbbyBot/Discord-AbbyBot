from collections.abc import Sequence

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from abbybot_core.db.models import Admin


class AdminRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, user_id: int) -> Admin | None:
        return await self._session.get(Admin, user_id)

    async def all(self) -> Sequence[Admin]:
        return (await self._session.scalars(select(Admin).order_by(Admin.created_at))).all()

    async def save(self, user_id: int, email: str, password_hash: str) -> None:
        values = {"email": email, "password_hash": password_hash}
        await self._session.execute(
            insert(Admin)
            .values(user_id=user_id, **values)
            .on_conflict_do_update(
                index_elements=[Admin.user_id], set_={**values, "updated_at": func.now()}
            )
        )

    async def remove(self, user_id: int) -> bool:
        result = await self._session.execute(delete(Admin).where(Admin.user_id == user_id))
        return bool(result.rowcount)  # type: ignore[attr-defined]

    async def logged_in(self, user_id: int) -> None:
        await self._session.execute(
            update(Admin).where(Admin.user_id == user_id).values(last_login_at=func.now())
        )
