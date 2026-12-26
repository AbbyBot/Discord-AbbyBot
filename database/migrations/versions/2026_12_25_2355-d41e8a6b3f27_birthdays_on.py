"""birthdays on

Revision ID: d41e8a6b3f27
Revises: b2c94f7d1e60
Create Date: 2026-12-25 23:55:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d41e8a6b3f27"
down_revision: str | Sequence[str] | None = "b2c94f7d1e60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("guilds", sa.Column("birthdays_on", sa.Date(), nullable=True))
    op.create_index(op.f("ix_users_birthday"), "users", ["birthday"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_users_birthday"), table_name="users")
    op.drop_column("guilds", "birthdays_on")
