from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.ticket import Ticket


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            "related_bag_id IS NOT NULL OR related_claim_id IS NOT NULL",
            name="has_related_entity",
        ),
        Index("ix_notifications_ticket_id_created_at", "ticket_id", "created_at"),
        Index("ix_notifications_related_bag_id", "related_bag_id"),
        Index("ix_notifications_related_claim_id", "related_claim_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="RESTRICT")
    )
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    related_bag_id: Mapped[int | None] = mapped_column(
        ForeignKey("bags.id", ondelete="RESTRICT")
    )
    related_claim_id: Mapped[int | None] = mapped_column(
        ForeignKey("claims.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    ticket: Mapped[Ticket] = relationship(lazy="joined")

    @property
    def ticket_code(self) -> str:
        return self.ticket.ticket_code

    @property
    def recipient_email(self) -> str | None:
        return self.ticket.email
