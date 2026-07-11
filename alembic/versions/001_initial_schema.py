"""Initial QuantOS schema — experiments, strategies, memory, market states."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Tables created via SQLAlchemy metadata at startup; Alembic tracks revision.
    # PostgreSQL-specific upgrades run in quantos.db.migrate.
    pass


def downgrade() -> None:
    pass
