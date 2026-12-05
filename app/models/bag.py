from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import BagStatus, sql_in_list
from app.models.flight import Flight


class Bag(Base):
    __tablename__ = "bags"
    __table_args__ = (
        CheckConstraint(
            "length(tag_code) = 9 AND substr(tag_code, 1, 3) = 'BT-'",
            name="tag_code_format",
        ),
        CheckConstraint("length(trim(description)) > 0", name="description_not_empty"),
        CheckConstraint("weight_kg IS NULL OR weight_kg > 0", name="weight_positive"),
        CheckConstraint(f"status IN ({sql_in_list(BagStatus)})", name="status_valid"),
        Index("ix_bags_owner_id", "owner_id"),
        Index("ix_bags_flight_id", "flight_id"),
        Index("ix_bags_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tag_code: Mapped[str] = mapped_column(String(9), unique=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    flight_id: Mapped[int] = mapped_column(
        ForeignKey("flights.id", ondelete="RESTRICT")
    )
    description: Mapped[str] = mapped_column(String(255))
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    status: Mapped[str] = mapped_column(
        String(20), server_default=BagStatus.REGISTRADO.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    flight: Mapped[Flight] = relationship(lazy="joined")
