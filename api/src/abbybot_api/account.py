"""What AbbyBot knows about the signed-in user, for them to decide. Not tied to any server."""

from typing import Self

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, model_validator

from abbybot_api.deps import Context, ContextDep, Login, LoginDep
from abbybot_core.services.birthdays import birthday

router = APIRouter(prefix="/api/me", tags=["account"])


class Birthday(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: int = Field(ge=1, le=31)
    month: int = Field(ge=1, le=12)

    @model_validator(mode="after")
    def _exists(self) -> Self:
        birthday(self.day, self.month)
        return self


class AccountSettings(BaseModel):
    participates: bool
    birthday: Birthday | None


class BirthdayIn(BaseModel):
    birthday: Birthday | None


class ParticipationIn(BaseModel):
    participates: bool


async def _settings(context: Context, login: Login) -> AccountSettings:
    user_id = int(login.session.user_id)
    date = await context.users.get_birthday(user_id)
    return AccountSettings(
        participates=await context.users.participates(user_id),
        birthday=Birthday(day=date.day, month=date.month) if date else None,
    )


@router.get("/settings")
async def account_settings(context: ContextDep, login: LoginDep) -> AccountSettings:
    return await _settings(context, login)


@router.put("/birthday")
async def set_birthday(context: ContextDep, login: LoginDep, body: BirthdayIn) -> AccountSettings:
    date = birthday(body.birthday.day, body.birthday.month) if body.birthday else None
    await context.users.set_birthday(int(login.session.user_id), date)
    return await _settings(context, login)


@router.put("/participation")
async def set_participation(
    context: ContextDep, login: LoginDep, body: ParticipationIn
) -> AccountSettings:
    """The same as /privacy in Discord: opting out erases what AbbyBot knows about the user."""
    user_id = int(login.session.user_id)
    if body.participates:
        await context.users.opt_in(user_id)
    else:
        await context.users.opt_out(user_id)
    return await _settings(context, login)
