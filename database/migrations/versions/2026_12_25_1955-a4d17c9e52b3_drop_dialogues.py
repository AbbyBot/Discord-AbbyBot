"""drop dialogues

Revision ID: a4d17c9e52b3
Revises: 3eee85945d0e
Create Date: 2026-12-25 19:55:44.918839

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a4d17c9e52b3"
down_revision: str | Sequence[str] | None = "3eee85945d0e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_index(op.f("ix_dialogues_category"), table_name="dialogues")
    op.drop_table("dialogues")
    op.drop_table("dialogue_categories")


def downgrade() -> None:
    """Downgrade schema (recreates the tables empty)."""
    op.create_table(
        "dialogue_categories",
        sa.Column("slug", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("slug", name=op.f("pk_dialogue_categories")),
    )
    op.create_table(
        "dialogues",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("locale", sa.String(length=8), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "length(btrim(message)) > 0", name=op.f("ck_dialogues_message_not_blank")
        ),
        sa.ForeignKeyConstraint(
            ["category"],
            ["dialogue_categories.slug"],
            name=op.f("fk_dialogues_category_dialogue_categories"),
        ),
        sa.ForeignKeyConstraint(
            ["locale"], ["languages.code"], name=op.f("fk_dialogues_locale_languages")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dialogues")),
    )
    op.create_index(
        op.f("ix_dialogues_category"), "dialogues", ["category", "locale"], unique=False
    )
