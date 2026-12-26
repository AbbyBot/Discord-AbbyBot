"""error alerts

Revision ID: c2b94f6d8e13
Revises: a83d5e1f7c26
Create Date: 2026-12-26 23:45:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c2b94f6d8e13"
down_revision: str | Sequence[str] | None = "a83d5e1f7c26"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # The errors that are already there are not news.
    op.add_column(
        "error_groups",
        sa.Column("alerted", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.alter_column("error_groups", "alerted", server_default=None)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("error_groups", "alerted")
