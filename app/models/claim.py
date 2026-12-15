from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.bag import Bag
from app.models.base import Base
from app.models.enums import (
    CLOSED_CLAIM_STATUSES,
    OPEN_CLAIM_STATUSES,
    OVERDUE_AFTER,
    ClaimStatus,
    ClaimType,
    sql_in_list,
)
from app.models.ticket import Ticket

_OPEN_WHERE = f"status IN ({sql_in_list(OPEN_CLAIM_STATUSES)})"


class Claim(Base):
    __tablename__ = "claims"
    __table_args__ = (
        CheckConstraint(f"type IN ({sql_in_list(ClaimType)})", name="type_valid"),
        CheckConstraint(f"status IN ({sql_in_list(ClaimStatus)})", name="status_valid"),
        CheckConstraint("length(trim(description)) > 0", name="description_not_empty"),
        CheckConstraint(
            f"(status IN ({sql_in_list(CLOSED_CLAIM_STATUSES)})) "
            "= (resolved_at IS NOT NULL)",
            name="resolved_at_matches_status",
        ),
        Index("ix_claims_ticket_id", "ticket_id"),
        Index("ix_claims_status_type", "status", "type"),
        Index("ix_claims_status_created_at", "status", "created_at"),
        # BR-06: at most one open claim (abierto / en_revision) per bag.
        Index(
            "uq_claims_open_bag_id",
            "bag_id",
            unique=True,
            postgresql_where=text(_OPEN_WHERE),
            sqlite_where=text(_OPEN_WHERE),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    bag_id: Mapped[int] = mapped_column(ForeignKey("bags.id", ondelete="RESTRICT"))
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="RESTRICT")
    )
    type: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), server_default=ClaimStatus.ABIERTO.value
    )
    resolution_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    bag: Mapped[Bag] = relationship(lazy="joined")
    ticket: Mapped[Ticket] = relationship(lazy="joined")

    @property
    def ticket_code(self) -> str:
        return self.ticket.ticket_code

    @property
    def passenger_name(self) -> str:
        return self.ticket.passenger_name

    @property
    def passenger_document(self) -> str | None:
        """Masked passport (last 4 characters) for staff; `None` until backfilled."""
        return self.ticket.passport_masked

    @property
    def bag_tag_code(self) -> str:
        return self.bag.tag_code

    def is_overdue_at(self, now: datetime) -> bool:
        """BR-08: not final and open for more than 48 hours at `now` (UTC)."""
        if self.status not in {s.value for s in OPEN_CLAIM_STATUSES}:
            return False
        created = self.created_at
        if created.tzinfo is None:  # SQLite returns naive datetimes
            created = created.replace(tzinfo=UTC)
        return now - created > OVERDUE_AFTER

    @property
    def is_overdue(self) -> bool:
        return self.is_overdue_at(datetime.now(UTC))
