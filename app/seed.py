"""Simulated data loader (RF-11): `python -m app.seed [--reset]`.

The data is for local demos and tests only. Every demo user shares the public
`DEMO_PASSWORD` below; it is stored hashed (bcrypt) like any other password and
must never be used outside a development or demo database.

The loader is idempotent: users are matched by email, flights by number and bags
by tag code. A bag that already exists is skipped together with its events,
claims and notifications, so running the command twice creates nothing new. The
whole run is one transaction. `--reset` first removes the seeded bags and their
dependent rows, then loads them again with fresh timestamps.
"""

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.database import get_session_factory
from app.core.security import hash_password
from app.models import Bag, BagEvent, Claim, Flight, Notification, User
from app.models.enums import BagStatus, ClaimStatus, ClaimType, UserRole
from app.repositories import (
    bag_repository,
    claim_repository,
    flight_repository,
    user_repository,
)
from app.services import notification_service

# Public demo credential, documented in the README. It protects no real data, so
# the hardcoded-password findings (ruff S105, bandit B105) are suppressed here only.
DEMO_PASSWORD = "Demo12345"  # noqa: S105  # nosec B105

_DOMAIN = "example.com"


@dataclass(frozen=True)
class UserSpec:
    key: str
    name: str
    role: UserRole

    @property
    def email(self) -> str:
        return f"{self.key}@{_DOMAIN}"


@dataclass(frozen=True)
class FlightSpec:
    number: str  # the leading letters identify the airline
    origin: str
    destination: str
    departure_days_ago: int


@dataclass(frozen=True)
class ClaimStep:
    status: ClaimStatus
    hours_ago: float
    comment: str | None = None


@dataclass(frozen=True)
class ClaimSpec:
    type: ClaimType
    description: str
    created_hours_ago: float
    steps: tuple[ClaimStep, ...] = ()


@dataclass(frozen=True)
class BagSpec:
    tag_code: str
    owner: str
    flight: str
    description: str
    # (status, location) following BR-03, spaced 12 hours apart from 120 hours ago.
    path: tuple[tuple[BagStatus, str], ...]
    claim: ClaimSpec | None = None


@dataclass
class SeedReport:
    users: int = 0
    flights: int = 0
    bags: int = 0
    events: int = 0
    claims: int = 0
    notifications: int = 0
    skipped_bags: int = 0
    removed_bags: int = 0


USERS = (
    UserSpec("supervisor", "Sofia Supervisor", UserRole.SUPERVISOR),
    UserSpec("agent1", "Andres Agente", UserRole.AGENT),
    UserSpec("agent2", "Alba Agente", UserRole.AGENT),
    UserSpec("ana", "Ana Pasajera", UserRole.PASSENGER),
    UserSpec("luis", "Luis Pasajero", UserRole.PASSENGER),
    UserSpec("marta", "Marta Pasajera", UserRole.PASSENGER),
    UserSpec("carlos", "Carlos Pasajero", UserRole.PASSENGER),
)

FLIGHTS = (
    FlightSpec("CM101", "PTY", "MIA", 6),
    FlightSpec("AV202", "BOG", "PTY", 5),
    FlightSpec("IB303", "MAD", "PTY", 5),
    FlightSpec("AA404", "MIA", "PTY", 4),
    FlightSpec("DL505", "ATL", "PTY", 6),
    FlightSpec("UA606", "IAH", "PTY", 4),
)

_R, _T, _D = BagStatus.REGISTRADO, BagStatus.EN_TRANSITO, BagStatus.RETRASADO
_L, _E, _X = BagStatus.LLEGADO, BagStatus.ENTREGADO, BagStatus.EXTRAVIADO
_PTY = "Tocumen International Airport"

BAGS = (
    BagSpec("BT-900001", "ana", "CM101", "Blue hard-shell suitcase", ((_R, _PTY),)),
    BagSpec(
        "BT-900002",
        "ana",
        "CM101",
        "Black backpack",
        ((_R, _PTY), (_T, "PTY sorting hall")),
    ),
    BagSpec(
        "BT-900003",
        "luis",
        "AV202",
        "Grey duffel bag",
        ((_R, "El Dorado Airport"), (_T, "BOG sorting hall")),
    ),
    BagSpec(
        "BT-900004",
        "luis",
        "AV202",
        "Red suitcase with ribbon",
        ((_R, "El Dorado Airport"), (_T, "BOG sorting hall"), (_D, "BOG sorting hall")),
        ClaimSpec(
            ClaimType.RETRASADA,
            "The bag did not arrive with the flight.",
            created_hours_ago=72,
        ),
    ),
    BagSpec(
        "BT-900005",
        "marta",
        "IB303",
        "Green carry-on",
        ((_R, "Madrid-Barajas Airport"), (_T, "MAD transfer"), (_D, "MAD transfer")),
        ClaimSpec(
            ClaimType.RETRASADA,
            "Still waiting for my bag after two days.",
            created_hours_ago=60,
            steps=(ClaimStep(ClaimStatus.EN_REVISION, 50),),
        ),
    ),
    BagSpec(
        "BT-900006",
        "marta",
        "IB303",
        "Brown leather suitcase",
        ((_R, "Madrid-Barajas Airport"), (_T, "MAD transfer"), (_X, "MAD transfer")),
        ClaimSpec(
            ClaimType.EXTRAVIADA,
            "The airline reports the bag as lost.",
            created_hours_ago=5,
        ),
    ),
    BagSpec(
        "BT-900007",
        "carlos",
        "AA404",
        "Silver suitcase",
        ((_R, "Miami International Airport"), (_T, "MIA gate"), (_L, _PTY)),
    ),
    BagSpec(
        "BT-900008",
        "carlos",
        "AA404",
        "Camera case",
        (
            (_R, "Miami International Airport"),
            (_T, "MIA gate"),
            (_L, _PTY),
            (_E, "Baggage claim 3"),
        ),
        ClaimSpec(
            ClaimType.DANADA,
            "The handle is broken.",
            created_hours_ago=78,
            steps=(
                ClaimStep(
                    ClaimStatus.RECHAZADO,
                    30,
                    "Damage is not covered by the airline policy.",
                ),
            ),
        ),
    ),
    BagSpec(
        "BT-900009",
        "ana",
        "DL505",
        "Large orange suitcase",
        (
            (_R, "Hartsfield-Jackson Airport"),
            (_T, "ATL gate"),
            (_L, _PTY),
            (_E, "Baggage claim 1"),
        ),
        ClaimSpec(
            ClaimType.DANADA,
            "A wheel came off during the flight.",
            created_hours_ago=80,
            steps=(
                ClaimStep(ClaimStatus.EN_REVISION, 70),
                ClaimStep(ClaimStatus.RESUELTO, 20, "Compensation issued."),
            ),
        ),
    ),
    BagSpec(
        "BT-900010",
        "luis",
        "DL505",
        "Yellow garment bag",
        (
            (_R, "Hartsfield-Jackson Airport"),
            (_T, "ATL gate"),
            (_X, "ATL transfer"),
            (_L, _PTY),
        ),
        ClaimSpec(
            ClaimType.EXTRAVIADA,
            "The bag was missing at the carousel.",
            created_hours_ago=90,
            steps=(ClaimStep(ClaimStatus.RESUELTO, 40, "Bag found and returned."),),
        ),
    ),
    BagSpec(
        "BT-900011",
        "marta",
        "UA606",
        "Purple trolley",
        ((_R, "Houston Airport"), (_T, "IAH sorting hall")),
    ),
    BagSpec(
        "BT-900012", "carlos", "UA606", "White sports bag", ((_R, "Houston Airport"),)
    ),
    BagSpec(
        "BT-900013",
        "ana",
        "AV202",
        "Navy blue suitcase",
        ((_R, "El Dorado Airport"), (_T, "BOG sorting hall"), (_D, "BOG sorting hall")),
        ClaimSpec(
            ClaimType.RETRASADA,
            "The bag did not arrive yet.",
            created_hours_ago=30,
        ),
    ),
    BagSpec(
        "BT-900014",
        "luis",
        "CM101",
        "Small cabin bag",
        (
            (_R, _PTY),
            (_T, "PTY sorting hall"),
            (_L, "Miami International Airport"),
            (_E, "Baggage claim 2"),
        ),
    ),
)

_PATH_START_HOURS_AGO = 120
_PATH_STEP_HOURS = 12


def _ago(now: datetime, hours: float) -> datetime:
    return now - timedelta(hours=hours)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def _ensure_users(db: Session, report: SeedReport) -> dict[str, User]:
    users: dict[str, User] = {}
    for spec in USERS:
        user = user_repository.get_by_email(db, spec.email)
        if user is None:
            user = user_repository.add(
                db,
                User(
                    name=spec.name,
                    email=spec.email,
                    password_hash=hash_password(DEMO_PASSWORD),
                    role=spec.role.value,
                ),
            )
            report.users += 1
        users[spec.key] = user
    return users


def _ensure_flights(
    db: Session, now: datetime, report: SeedReport
) -> dict[str, Flight]:
    flights: dict[str, Flight] = {}
    for spec in FLIGHTS:
        found = flight_repository.find_by_number(db, spec.number)
        if found:
            flights[spec.number] = found[0]
            continue
        departure = (now - timedelta(days=spec.departure_days_ago)).replace(
            minute=0, second=0, microsecond=0
        )
        flight = Flight(
            number=spec.number,
            origin=spec.origin,
            destination=spec.destination,
            departure_at=departure,
        )
        db.add(flight)
        db.flush()
        flights[spec.number] = flight
        report.flights += 1
    return flights


def _notify(db: Session, notification: Notification, at: datetime) -> None:
    """Backdate a notification and mark it as delivered (no SMTP in the seed)."""
    notification.created_at = at
    notification.sent_at = at


def _create_bag(
    db: Session,
    spec: BagSpec,
    owner: User,
    flight: Flight,
    agent: User,
    now: datetime,
    report: SeedReport,
) -> Bag:
    registered_at = _ago(now, _PATH_START_HOURS_AGO)
    bag = bag_repository.add(
        db,
        Bag(
            tag_code=spec.tag_code,
            owner_id=owner.id,
            flight_id=flight.id,
            description=spec.description,
            status=spec.path[-1][0].value,
            created_at=registered_at,
        ),
    )
    report.bags += 1
    for index, (status, location) in enumerate(spec.path):
        at = registered_at + timedelta(hours=index * _PATH_STEP_HOURS)
        event = bag_repository.add_event(
            db,
            BagEvent(
                bag_id=bag.id,
                status=status.value,
                location=location,
                created_by=agent.id,
                created_at=at,
            ),
        )
        report.events += 1
        if index > 0:  # the registration event does not notify (RF-03)
            bag.status = status.value
            _notify(
                db, notification_service.notify_bag_status_changed(db, bag, event), at
            )
            report.notifications += 1
    bag.status = spec.path[-1][0].value
    return bag


def _create_claim(
    db: Session,
    spec: ClaimSpec,
    bag: Bag,
    owner: User,
    now: datetime,
    report: SeedReport,
) -> None:
    created_at = _ago(now, spec.created_hours_ago)
    claim = claim_repository.add(
        db,
        Claim(
            bag_id=bag.id,
            claimant_id=owner.id,
            type=spec.type.value,
            description=spec.description,
            status=ClaimStatus.ABIERTO.value,
            created_at=created_at,
        ),
    )
    report.claims += 1
    _notify(db, notification_service.notify_claim_created(db, claim, bag), created_at)
    report.notifications += 1
    for step in spec.steps:
        at = _ago(now, step.hours_ago)
        claim.status = step.status.value
        if step.comment:
            claim.resolution_note = step.comment
        if step.status in (ClaimStatus.RESUELTO, ClaimStatus.RECHAZADO):
            claim.resolved_at = at
        _notify(
            db, notification_service.notify_claim_status_changed(db, claim, bag), at
        )
        report.notifications += 1


def purge_seed_bags(db: Session) -> int:
    """Delete the seeded bags with their events, claims and notifications."""
    tag_codes = [spec.tag_code for spec in BAGS]
    bag_ids = list(db.scalars(select(Bag.id).where(Bag.tag_code.in_(tag_codes))))
    if not bag_ids:
        return 0
    claim_ids = list(db.scalars(select(Claim.id).where(Claim.bag_id.in_(bag_ids))))
    db.execute(
        delete(Notification).where(
            Notification.related_bag_id.in_(bag_ids)
            | Notification.related_claim_id.in_(claim_ids)
        )
    )
    db.execute(delete(Claim).where(Claim.id.in_(claim_ids)))
    db.execute(delete(BagEvent).where(BagEvent.bag_id.in_(bag_ids)))
    db.execute(delete(Bag).where(Bag.id.in_(bag_ids)))
    db.flush()
    return len(bag_ids)


def run(db: Session, *, reset: bool = False, now: datetime | None = None) -> SeedReport:
    """Load the simulated data in one transaction and return what was created."""
    now = _as_utc(now) if now is not None else datetime.now(UTC)
    report = SeedReport()
    try:
        if reset:
            report.removed_bags = purge_seed_bags(db)
        users = _ensure_users(db, report)
        flights = _ensure_flights(db, now, report)
        agent = users["agent1"]
        for spec in BAGS:
            if bag_repository.get_by_tag_code(db, spec.tag_code) is not None:
                report.skipped_bags += 1
                continue
            owner = users[spec.owner]
            bag = _create_bag(db, spec, owner, flights[spec.flight], agent, now, report)
            if spec.claim is not None:
                _create_claim(db, spec.claim, bag, owner, now, report)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.seed", description="Load simulated BagTrack data."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="remove the seeded bags (with events, claims and notifications) first",
    )
    args = parser.parse_args(argv)
    with get_session_factory()() as db:
        report = run(db, reset=args.reset)
    print(
        f"Seed complete: {report.users} users, {report.flights} flights, "
        f"{report.bags} bags, {report.events} events, {report.claims} claims, "
        f"{report.notifications} notifications created "
        f"({report.skipped_bags} bags already present, "
        f"{report.removed_bags} removed by --reset)."
    )
    print(f"Demo accounts: <key>@{_DOMAIN} with the demo password (see README).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
