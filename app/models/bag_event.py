from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import BagStatus, sql_in_list


class BagEvent(Base):
    """Append-only history of bag status changes."""

    __tablename__ = "bag_events"
    __table_args__ = (
        CheckConstraint(f"status IN ({sql_in_list(BagStatus)})", name="status_valid"),
        CheckConstraint("length(trim(location)) > 0", name="location_not_empty"),
        Index("ix_bag_events_bag_id_created_at", "bag_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    bag_id: Mapped[int] = mapped_column(ForeignKey("bags.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(20))
    location: Mapped[str] = mapped_column(String(120))
    note: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
