"""telemetry

Revision ID: a83d5e1f7c26
Revises: f5c7a92e4d18
Create Date: 2026-12-26 22:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a83d5e1f7c26"
down_revision: str | Sequence[str] | None = "f5c7a92e4d18"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "command_usage",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("command", sa.String(length=100), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("day", "command", "outcome", name=op.f("pk_command_usage")),
    )
    op.create_table(
        "error_groups",
        sa.Column("code", sa.String(length=8), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("place", sa.String(length=100), nullable=False),
        sa.Column("type", sa.String(length=150), nullable=False),
        sa.Column("detail", sa.String(length=100), nullable=True),
        sa.Column("location", sa.String(length=250), nullable=False),
        sa.Column("trace", sa.Text(), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("first_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_error_groups")),
    )
    op.create_index(op.f("ix_error_groups_last_at"), "error_groups", ["last_at"])
    op.create_table(
        "error_guilds",
        sa.Column("code", sa.String(length=8), nullable=False),
        sa.Column("guild_id", sa.BigInteger(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("last_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["code"],
            ["error_groups.code"],
            name=op.f("fk_error_guilds_code_error_groups"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["guild_id"],
            ["guilds.id"],
            name=op.f("fk_error_guilds_guild_id_guilds"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("code", "guild_id", name=op.f("pk_error_guilds")),
    )
    op.create_index(op.f("ix_error_guilds_guild_id"), "error_guilds", ["guild_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("error_guilds")
    op.drop_table("error_groups")
    op.drop_table("command_usage")
