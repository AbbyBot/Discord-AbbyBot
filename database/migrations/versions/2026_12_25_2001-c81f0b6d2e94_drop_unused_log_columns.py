"""drop unused log columns

The log channels now live in ``guilds.settings``, one per log category.

Revision ID: c81f0b6d2e94
Revises: a4d17c9e52b3
Create Date: 2026-12-25 20:01:55.166887

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c81f0b6d2e94"
down_revision: str | Sequence[str] | None = "a4d17c9e52b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_column("guilds", "logs_channel_id")
    op.drop_column("guilds", "logs_enabled")


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column(
        "guilds",
        sa.Column("logs_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("guilds", sa.Column("logs_channel_id", sa.BigInteger(), nullable=True))
