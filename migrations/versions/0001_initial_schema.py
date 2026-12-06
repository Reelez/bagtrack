"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-05 17:45:57.850896
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "flights",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("number", sa.String(length=10), nullable=False),
        sa.Column("origin", sa.String(length=3), nullable=False),
        sa.Column("destination", sa.String(length=3), nullable=False),
        sa.Column("departure_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "length(destination) = 3", name=op.f("ck_flights_destination_iata_length")
        ),
        sa.CheckConstraint(
            "length(origin) = 3", name=op.f("ck_flights_origin_iata_length")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_flights")),
        sa.UniqueConstraint(
            "number", "departure_at", name=op.f("uq_flights_number_departure_at")
        ),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('passenger', 'agent', 'supervisor')",
            name=op.f("ck_users_role_valid"),
        ),
        sa.CheckConstraint(
            "length(trim(name)) > 0", name=op.f("ck_users_name_not_empty")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_table(
        "bags",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tag_code", sa.String(length=9), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("flight_id", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("weight_kg", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column(
            "status", sa.String(length=20), server_default="registrado", nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(tag_code) = 9 AND substr(tag_code, 1, 3) = 'BT-'",
            name=op.f("ck_bags_tag_code_format"),
        ),
        sa.CheckConstraint(
            "status IN ('registrado', 'en_transito', 'retrasado', 'llegado', 'entregado', 'extraviado')",
            name=op.f("ck_bags_status_valid"),
        ),
        sa.CheckConstraint(
            "length(trim(description)) > 0", name=op.f("ck_bags_description_not_empty")
        ),
        sa.CheckConstraint(
            "weight_kg IS NULL OR weight_kg > 0", name=op.f("ck_bags_weight_positive")
        ),
        sa.ForeignKeyConstraint(
            ["flight_id"],
            ["flights.id"],
            name=op.f("fk_bags_flight_id_flights"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name=op.f("fk_bags_owner_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bags")),
        sa.UniqueConstraint("tag_code", name=op.f("uq_bags_tag_code")),
    )
    with op.batch_alter_table("bags", schema=None) as batch_op:
        batch_op.create_index("ix_bags_flight_id", ["flight_id"], unique=False)
        batch_op.create_index("ix_bags_owner_id", ["owner_id"], unique=False)
        batch_op.create_index("ix_bags_status", ["status"], unique=False)

    op.create_table(
        "bag_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("bag_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("location", sa.String(length=120), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('registrado', 'en_transito', 'retrasado', 'llegado', 'entregado', 'extraviado')",
            name=op.f("ck_bag_events_status_valid"),
        ),
        sa.CheckConstraint(
            "length(trim(location)) > 0", name=op.f("ck_bag_events_location_not_empty")
        ),
        sa.ForeignKeyConstraint(
            ["bag_id"],
            ["bags.id"],
            name=op.f("fk_bag_events_bag_id_bags"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_bag_events_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bag_events")),
    )
    with op.batch_alter_table("bag_events", schema=None) as batch_op:
        batch_op.create_index(
            "ix_bag_events_bag_id_created_at", ["bag_id", "created_at"], unique=False
        )

    op.create_table(
        "claims",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("bag_id", sa.Integer(), nullable=False),
        sa.Column("claimant_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="abierto", nullable=False
        ),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(status IN ('resuelto', 'rechazado')) = (resolved_at IS NOT NULL)",
            name=op.f("ck_claims_resolved_at_matches_status"),
        ),
        sa.CheckConstraint(
            "status IN ('abierto', 'en_revision', 'resuelto', 'rechazado')",
            name=op.f("ck_claims_status_valid"),
        ),
        sa.CheckConstraint(
            "type IN ('retrasada', 'extraviada', 'danada')",
            name=op.f("ck_claims_type_valid"),
        ),
        sa.CheckConstraint(
            "length(trim(description)) > 0",
            name=op.f("ck_claims_description_not_empty"),
        ),
        sa.ForeignKeyConstraint(
            ["bag_id"],
            ["bags.id"],
            name=op.f("fk_claims_bag_id_bags"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["claimant_id"],
            ["users.id"],
            name=op.f("fk_claims_claimant_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_claims")),
    )
    with op.batch_alter_table("claims", schema=None) as batch_op:
        batch_op.create_index("ix_claims_claimant_id", ["claimant_id"], unique=False)
        batch_op.create_index(
            "ix_claims_status_created_at", ["status", "created_at"], unique=False
        )
        batch_op.create_index("ix_claims_status_type", ["status", "type"], unique=False)
        batch_op.create_index(
            "uq_claims_open_bag_id",
            ["bag_id"],
            unique=True,
            postgresql_where=sa.text("status IN ('abierto', 'en_revision')"),
            sqlite_where=sa.text("status IN ('abierto', 'en_revision')"),
        )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("related_bag_id", sa.Integer(), nullable=True),
        sa.Column("related_claim_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "related_bag_id IS NOT NULL OR related_claim_id IS NOT NULL",
            name=op.f("ck_notifications_has_related_entity"),
        ),
        sa.ForeignKeyConstraint(
            ["related_bag_id"],
            ["bags.id"],
            name=op.f("fk_notifications_related_bag_id_bags"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["related_claim_id"],
            ["claims.id"],
            name=op.f("fk_notifications_related_claim_id_claims"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_notifications_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
    )
    with op.batch_alter_table("notifications", schema=None) as batch_op:
        batch_op.create_index(
            "ix_notifications_related_bag_id", ["related_bag_id"], unique=False
        )
        batch_op.create_index(
            "ix_notifications_related_claim_id", ["related_claim_id"], unique=False
        )
        batch_op.create_index(
            "ix_notifications_user_id_created_at",
            ["user_id", "created_at"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("notifications", schema=None) as batch_op:
        batch_op.drop_index("ix_notifications_user_id_created_at")
        batch_op.drop_index("ix_notifications_related_claim_id")
        batch_op.drop_index("ix_notifications_related_bag_id")

    op.drop_table("notifications")
    with op.batch_alter_table("claims", schema=None) as batch_op:
        batch_op.drop_index(
            "uq_claims_open_bag_id",
            postgresql_where=sa.text("status IN ('abierto', 'en_revision')"),
            sqlite_where=sa.text("status IN ('abierto', 'en_revision')"),
        )
        batch_op.drop_index("ix_claims_status_type")
        batch_op.drop_index("ix_claims_status_created_at")
        batch_op.drop_index("ix_claims_claimant_id")

    op.drop_table("claims")
    with op.batch_alter_table("bag_events", schema=None) as batch_op:
        batch_op.drop_index("ix_bag_events_bag_id_created_at")

    op.drop_table("bag_events")
    with op.batch_alter_table("bags", schema=None) as batch_op:
        batch_op.drop_index("ix_bags_status")
        batch_op.drop_index("ix_bags_owner_id")
        batch_op.drop_index("ix_bags_flight_id")

    op.drop_table("bags")
    op.drop_table("users")
    op.drop_table("flights")
