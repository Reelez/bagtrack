from pydantic import BaseModel, ConfigDict

from app.schemas.common import UtcDatetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_code: str
    recipient_email: str | None
    subject: str
    body: str
    related_bag_id: int | None
    related_claim_id: int | None
    created_at: UtcDatetime
    sent_at: UtcDatetime | None
    read_at: UtcDatetime | None
