"""retire survivor messages

AbbyBot is no longer a survivor. The seed only adds messages, so the old ones are deleted here; it
adds the ones that replace them.

Revision ID: b6f20c8d4a17
Revises: e7d1b3a95f42
Create Date: 2026-12-27 23:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b6f20c8d4a17"
down_revision: str | Sequence[str] | None = "e7d1b3a95f42"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RETIRED = (
    "I'm a survivor, {user_mention}. What's your excuse?",
    "You know, surviving isn't easy. You better have a good reason for calling me, {user_mention}.",
    "Abby Monroe at your service... but don't push your luck.",
    "I survived a revolution. What do you think I can't handle?",
    "Survival tip #101: Always call Abby when in doubt.",
    "I didn't survive machines and a revolution just to get bothered like this.",
    "I've fought machines deadlier than you, so don't push me.",
    "A deleted message... Out there, mistakes don't get an undo button.",
    "Second thoughts, {user_mention}? That's how survivors stay alive.",
    "Soy una superviviente, {user_mention}. ¿Cuál es tu excusa?",
    "Sabes, sobrevivir no es fácil. "
    "Más te vale tener una buena razón para llamarme, {user_mention}.",
    "Abby Monroe a tu servicio... pero no te pases de la raya.",
    "Sobreviví a una revolución. ¿Crees que no puedo manejar lo que sea?",
    "Consejo de supervivencia #101: Siempre llama a Abby cuando tengas dudas.",
    "No sobreviví a máquinas y una revolución solo para que me molesten así.",
    "He luchado contra máquinas más mortales que tú, así que no me pongas a prueba.",
    "Un mensaje borrado... Allá afuera, los errores no tienen botón de deshacer.",
    "¿Lo pensaste mejor, {user_mention}? Así es como sobreviven los supervivientes.",
)


def upgrade() -> None:
    """Upgrade data."""
    messages = sa.table("event_messages", sa.column("message", sa.Text))
    op.execute(messages.delete().where(messages.c.message.in_(RETIRED)))


def downgrade() -> None:
    """Nothing to undo: the seed of the previous version adds them again."""
