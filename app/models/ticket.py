from datetime import datetime

from sqlalchemy import CHAR, CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.tickets import (
    CEDULA_HASH_LENGTH,
    PASSPORT_MASKED_LENGTH,
    TICKET_CODE_LENGTH,
)
from app.models.base import Base
from app.models.flight import Flight


class Ticket(Base):
    """Simulated purchase of one passenger for one flight (ADR-0009).

    Read-only reference data loaded by the seed; it is not a booking system. The
    ID document is stored only as an HMAC digest (`cedula_hash`) and, for staff
    display, a masked form with its last 4 characters (`passport_masked`).
    """

    __tablename__ = "tickets"
    __table_args__ = (
        CheckConstraint(
            f"length(ticket_code) = {TICKET_CODE_LENGTH}", name="ticket_code_length"
        ),
        CheckConstraint(
            "length(trim(passenger_name)) > 0", name="passenger_name_not_empty"
        ),
        CheckConstraint(
            f"length(cedula_hash) = {CEDULA_HASH_LENGTH}", name="cedula_hash_length"
        ),
        Index("ix_tickets_flight_id", "flight_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_code: Mapped[str] = mapped_column(String(TICKET_CODE_LENGTH), unique=True)
    passenger_name: Mapped[str] = mapped_column(String(120))
    cedula_hash: Mapped[str] = mapped_column(CHAR(CEDULA_HASH_LENGTH))
    passport_masked: Mapped[str | None] = mapped_column(String(PASSPORT_MASKED_LENGTH))
    email: Mapped[str | None] = mapped_column(String(254))
    flight_id: Mapped[int] = mapped_column(
        ForeignKey("flights.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    flight: Mapped[Flight] = relationship(lazy="joined")
