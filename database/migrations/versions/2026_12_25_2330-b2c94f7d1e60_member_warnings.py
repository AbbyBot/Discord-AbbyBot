"""member warnings

Revision ID: b2c94f7d1e60
Revises: e7a3b5c81d06
Create Date: 2026-12-25 23:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b2c94f7d1e60"
down_revision: str | Sequence[str] | None = "e7a3b5c81d06"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "member_warnings",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("guild_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("user_name", sa.String(length=100), nullable=False),
        sa.Column("moderator_id", sa.BigInteger(), nullable=True),
        sa.Column("moderator_name", sa.String(length=100), nullable=True),
        sa.Column("reason", sa.String(length=400), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["guild_id"],
            ["guilds.id"],
            name=op.f("fk_member_warnings_guild_id_guilds"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_member_warnings")),
    )
    op.create_index(
        "ix_member_warnings_guild_id_user_id", "member_warnings", ["guild_id", "user_id"]
    )
    op.create_index(op.f("ix_member_warnings_moderator_id"), "member_warnings", ["moderator_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("member_warnings")
