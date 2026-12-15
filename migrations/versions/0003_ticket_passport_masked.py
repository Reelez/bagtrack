"""masked passport on tickets (ADR-0009 addendum)

Adds the nullable `tickets.passport_masked`, the passenger passport with only its
last 4 characters visible, so staff can identify a passenger. The full document is
still stored only as `cedula_hash`. A hash cannot be reversed, so existing rows stay
NULL until `python -m app.seed` fills them.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-14 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("tickets", schema=None) as batch_op:
        batch_op.add_column(sa.Column("passport_masked", sa.String(32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tickets", schema=None) as batch_op:
        batch_op.drop_column("passport_masked")
