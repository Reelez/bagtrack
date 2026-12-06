"""tickets without passenger accounts (ADR-0009)

Adds `tickets`, moves the owner of bags, claims and notifications from users to
tickets, drops `bags.flight_id` (the flight is the ticket's) and removes the
`passenger` role. The operational tables are emptied in both directions: the data
is simulated and is loaded again with `python -m app.seed`. Take a backup first.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OPEN_WHERE = "status IN ('abierto', 'en_revision')"
_ROLE_CHECK_NEW = "role IN ('agent', 'supervisor')"
_ROLE_CHECK_OLD = "role IN ('passenger', 'agent', 'supervisor')"


def _empty_operational_tables() -> None:
    """Delete children before parents so every foreign key stays satisfied."""
    for table in ("notifications", "claims", "bag_events", "bags"):
        op.execute(sa.text(f"DELETE FROM {table}"))  # noqa: S608  # nosec B608


def _replace_role_check(expression: str) -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_users_role_valid"), type_="check")
        batch_op.create_check_constraint(op.f("ck_users_role_valid"), expression)


def upgrade() -> None:
    op.create_table(
        "tickets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ticket_code", sa.String(length=6), nullable=False),
        sa.Column("passenger_name", sa.String(length=120), nullable=False),
        sa.Column("cedula_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("flight_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(cedula_hash) = 64", name=op.f("ck_tickets_cedula_hash_length")
        ),
        sa.CheckConstraint(
            "length(trim(passenger_name)) > 0",
            name=op.f("ck_tickets_passenger_name_not_empty"),
        ),
        sa.CheckConstraint(
            "length(ticket_code) = 6", name=op.f("ck_tickets_ticket_code_length")
        ),
        sa.ForeignKeyConstraint(
            ["flight_id"],
            ["flights.id"],
            name=op.f("fk_tickets_flight_id_flights"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tickets")),
        sa.UniqueConstraint("ticket_code", name=op.f("uq_tickets_ticket_code")),
    )
    with op.batch_alter_table("tickets", schema=None) as batch_op:
        batch_op.create_index("ix_tickets_flight_id", ["flight_id"], unique=False)

    # Demo data only: the tables are emptied so the new NOT NULL columns need no
    # default value (ADR-0009).
    _empty_operational_tables()
    op.execute(sa.text("DELETE FROM users WHERE role = 'passenger'"))
    _replace_role_check(_ROLE_CHECK_NEW)

    with op.batch_alter_table("bags", schema=None) as batch_op:
        batch_op.drop_index("ix_bags_owner_id")
        batch_op.drop_index("ix_bags_flight_id")
        batch_op.drop_constraint(op.f("fk_bags_owner_id_users"), type_="foreignkey")
        batch_op.drop_constraint(op.f("fk_bags_flight_id_flights"), type_="foreignkey")
        batch_op.drop_column("owner_id")
        batch_op.drop_column("flight_id")
        batch_op.add_column(sa.Column("ticket_id", sa.Integer(), nullable=False))
        batch_op.create_foreign_key(
            op.f("fk_bags_ticket_id_tickets"),
            "tickets",
            ["ticket_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index("ix_bags_ticket_id", ["ticket_id"], unique=False)

    with op.batch_alter_table("claims", schema=None) as batch_op:
        batch_op.drop_index("ix_claims_claimant_id")
        batch_op.drop_constraint(
            op.f("fk_claims_claimant_id_users"), type_="foreignkey"
        )
        batch_op.drop_column("claimant_id")
        batch_op.add_column(sa.Column("ticket_id", sa.Integer(), nullable=False))
        batch_op.create_foreign_key(
            op.f("fk_claims_ticket_id_tickets"),
            "tickets",
            ["ticket_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index("ix_claims_ticket_id", ["ticket_id"], unique=False)

    with op.batch_alter_table("notifications", schema=None) as batch_op:
        batch_op.drop_index("ix_notifications_user_id_created_at")
        batch_op.drop_constraint(
            op.f("fk_notifications_user_id_users"), type_="foreignkey"
        )
        batch_op.drop_column("user_id")
        batch_op.add_column(sa.Column("ticket_id", sa.Integer(), nullable=False))
        batch_op.create_foreign_key(
            op.f("fk_notifications_ticket_id_tickets"),
            "tickets",
            ["ticket_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index(
            "ix_notifications_ticket_id_created_at",
            ["ticket_id", "created_at"],
            unique=False,
        )


def downgrade() -> None:
    _empty_operational_tables()

    with op.batch_alter_table("notifications", schema=None) as batch_op:
        batch_op.drop_index("ix_notifications_ticket_id_created_at")
        batch_op.drop_constraint(
            op.f("fk_notifications_ticket_id_tickets"), type_="foreignkey"
        )
        batch_op.drop_column("ticket_id")
        batch_op.add_column(sa.Column("user_id", sa.Integer(), nullable=False))
        batch_op.create_foreign_key(
            op.f("fk_notifications_user_id_users"),
            "users",
            ["user_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index(
            "ix_notifications_user_id_created_at",
            ["user_id", "created_at"],
            unique=False,
        )

    with op.batch_alter_table("claims", schema=None) as batch_op:
        batch_op.drop_index("ix_claims_ticket_id")
        batch_op.drop_constraint(
            op.f("fk_claims_ticket_id_tickets"), type_="foreignkey"
        )
        batch_op.drop_column("ticket_id")
        batch_op.add_column(sa.Column("claimant_id", sa.Integer(), nullable=False))
        batch_op.create_foreign_key(
            op.f("fk_claims_claimant_id_users"),
            "users",
            ["claimant_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index("ix_claims_claimant_id", ["claimant_id"], unique=False)

    with op.batch_alter_table("bags", schema=None) as batch_op:
        batch_op.drop_index("ix_bags_ticket_id")
        batch_op.drop_constraint(op.f("fk_bags_ticket_id_tickets"), type_="foreignkey")
        batch_op.drop_column("ticket_id")
        batch_op.add_column(sa.Column("owner_id", sa.Integer(), nullable=False))
        batch_op.add_column(sa.Column("flight_id", sa.Integer(), nullable=False))
        batch_op.create_foreign_key(
            op.f("fk_bags_owner_id_users"),
            "users",
            ["owner_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_foreign_key(
            op.f("fk_bags_flight_id_flights"),
            "flights",
            ["flight_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index("ix_bags_owner_id", ["owner_id"], unique=False)
        batch_op.create_index("ix_bags_flight_id", ["flight_id"], unique=False)

    _replace_role_check(_ROLE_CHECK_OLD)

    with op.batch_alter_table("tickets", schema=None) as batch_op:
        batch_op.drop_index("ix_tickets_flight_id")
    op.drop_table("tickets")
