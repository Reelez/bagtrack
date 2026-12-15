"""ORM models. Importing this package registers every table on `Base.metadata`."""

from app.models.bag import Bag
from app.models.bag_event import BagEvent
from app.models.base import Base
from app.models.claim import Claim
from app.models.flight import Flight
from app.models.notification import Notification
from app.models.ticket import Ticket
from app.models.user import User

__all__ = [
    "Bag",
    "BagEvent",
    "Base",
    "Claim",
    "Flight",
    "Notification",
    "Ticket",
    "User",
]
