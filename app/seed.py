"""Simulated data loader (RF-11): `python -m app.seed [--reset]`.

The data is for local demos and tests only. Every demo user shares the public
`DEMO_PASSWORD` below; it is stored hashed (bcrypt) like any other password and
must never be used outside a development or demo database.

The demo tickets (ADR-0009) have fixed codes and fictitious passport numbers that are
PUBLIC data, printed by the command and listed in the README. The passport number is
stored only as an HMAC-SHA256 keyed with `ID_HASH_KEY`, like any other ticket.

The loader is idempotent: users are matched by email, flights by number, tickets
by code and bags by tag code. A bag that already exists is skipped together with
its events, claims and notifications, so running the command twice creates
nothing new. A demo ticket whose stored hash no longer matches the configured
`ID_HASH_KEY` is re-hashed in place. The whole run is one transaction. `--reset`
first removes the seeded bags and their dependent rows, then loads them again
with fresh timestamps.
"""

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.database import get_session_factory
from app.core.security import hash_password
from app.core.tickets import hash_cedula, mask_cedula, normalize_cedula
from app.models import Bag, BagEvent, Claim, Flight, Notification, Ticket, User
from app.models.enums import BagStatus, ClaimStatus, ClaimType, UserRole
from app.repositories import (
    bag_repository,
    claim_repository,
    flight_repository,
    ticket_repository,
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
    # Negative values place the departure in the future (check-in still open).
    departure_hours_ago: int


@dataclass(frozen=True)
class TicketSpec:
    """A demo ticket. Codes and ID documents are PUBLIC fictitious data."""

    code: str
    flight: str
    passenger_name: str
    cedula: str
    email: str | None = None
    scenario: str = ""  # what a lookup shows; printed by the command and in the README


@dataclass(frozen=True)
class EventSpec:
    status: BagStatus
    hours_ago: float
    location: str
    note: str | None = None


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
    ticket: str  # ticket code, matches `TicketSpec.code`
    description: str
    weight_kg: str | None
    # Events from the oldest to the newest; the transitions follow BR-03.
    route: tuple[EventSpec, ...]
    claim: ClaimSpec | None = None


@dataclass
class SeedReport:
    users: int = 0
    flights: int = 0
    tickets: int = 0
    rehashed: int = 0
    masked: int = 0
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
)

FLIGHTS = (
    FlightSpec("CM101", "PTY", "MIA", -4),  # departs in four hours
    FlightSpec("AV202", "BOG", "PTY", 110),
    FlightSpec("IB303", "MAD", "PTY", 118),
    FlightSpec("AA404", "MIA", "PTY", 100),
    FlightSpec("DL505", "ATL", "PTY", 100),
    FlightSpec("UA606", "IAH", "PTY", 90),
    FlightSpec("CM707", "PTY", "MAD", 14),  # long haul, landed about five hours ago
)

# Codes use the ticket alphabet (no 0, O, 1, I). Only tickets with an email get
# SMTP messages; the others store their notifications with `sent_at = NULL`.
TICKETS = (
    TicketSpec(
        "Q4K7MZ",
        "CM101",
        "Ana Pérez",
        "PA1234567",
        "ana.perez@example.com",
        "Vuelo CM101 próximo; una maleta registrada y otra cargada (con correo)",
    ),
    TicketSpec(
        "R5N8PA",
        "AV202",
        "Luis Chen",
        "PB2345678",
        "luis.chen@example.com",
        "Maleta retrasada con reclamo abierto de más de 48 horas (con correo)",
    ),
    TicketSpec(
        "S6T9QB",
        "IB303",
        "Marta Gómez",
        "PC3456789",
        None,
        "Maleta retrasada con reclamo en revisión de más de 48 horas (sin correo)",
    ),
    TicketSpec(
        "T7V2RC",
        "AA404",
        "Carlos Ruiz",
        "PD4567890",
        "carlos.ruiz@example.com",
        "Una maleta llegada y otra entregada con reclamo por daño rechazado",
    ),
    TicketSpec(
        "U8W3SD",
        "DL505",
        "Diana Castillo",
        "PE5678901",
        None,
        "Maleta entregada con reclamo por daño resuelto (sin correo)",
    ),
    TicketSpec(
        "V9X4TE",
        "UA606",
        "Omar Vargas",
        "PF6789012",
        "omar.vargas@example.com",
        "Maleta extraviada con reclamo abierto reciente (con correo)",
    ),
    TicketSpec(
        "W2Y5UF",
        "CM101",
        "Elena Quintero",
        "PG7890123",
        None,
        "Maleta en tránsito, sin reclamos (sin correo)",
    ),
    TicketSpec(
        "X3Z6VG",
        "AV202",
        "Pedro Samaniego",
        "PH8901234",
        "pedro.samaniego@example.com",
        "Maleta llegada a la sala de llegadas, sin reclamos (con correo)",
    ),
    TicketSpec(
        "Y4A7WH",
        "IB303",
        "Sofía Mendoza",
        "PJ9012345",
        None,
        "Ticket sin maletas registradas (sin correo)",
    ),
    TicketSpec(
        "Z5B8XJ",
        "DL505",
        "Kevin Lee",
        "PK0123456",
        "kevin.lee@example.com",
        "Maleta extraviada y recuperada, reclamo resuelto (con correo)",
    ),
    TicketSpec(
        "MAL3TA",
        "CM707",
        "Valeria Moreno",
        "PM3000003",
        "valeria.moreno@example.com",
        "Tres maletas en tres fases: entregada, llegada a la banda y retrasada, "
        "sin reclamos para probar el flujo completo (con correo)",
    ),
)

_R, _T, _D = BagStatus.REGISTRADO, BagStatus.EN_TRANSITO, BagStatus.RETRASADO
_L, _E, _X = BagStatus.LLEGADO, BagStatus.ENTREGADO, BagStatus.EXTRAVIADO

_CHECK_IN = "Mostrador de registro"
_NOTE_CHECK_IN = "Equipaje etiquetado y recibido en el mostrador"
_NOTE_LOADED = "Control de seguridad superado y maleta cargada en la aeronave"


def _checked_in(airport: str, hours_ago: float) -> EventSpec:
    return EventSpec(_R, hours_ago, f"{airport} - {_CHECK_IN}", _NOTE_CHECK_IN)


def _loaded(airport: str, flight: str, hours_ago: float) -> EventSpec:
    return EventSpec(
        _T, hours_ago, f"{airport} - Carga en aeronave {flight}", _NOTE_LOADED
    )


# Fourteen bags: every status, claims in the four statuses (two of them overdue) and
# the claim-free flagship ticket MAL3TA with three bags in three phases.
BAGS = (
    BagSpec(
        "BT-900001",
        "Q4K7MZ",
        "Maleta rígida azul",
        "21.50",
        (_checked_in("PTY", 2),),
    ),
    BagSpec(
        "BT-900002",
        "Q4K7MZ",
        "Mochila negra",
        "9.80",
        (_checked_in("PTY", 2), _loaded("PTY", "CM101", 0.5)),
    ),
    BagSpec(
        "BT-900003",
        "R5N8PA",
        "Maleta gris con correa",
        "18.20",
        (
            _checked_in("BOG", 113),
            _loaded("BOG", "AV202", 111),
            EventSpec(
                _D,
                106,
                "PTY - Sala de llegadas",
                "No llegó con el vuelo AV202; se inició la búsqueda",
            ),
        ),
        ClaimSpec(
            ClaimType.RETRASADA,
            "La maleta no llegó con mi vuelo y sigo sin noticias.",
            created_hours_ago=72,
        ),
    ),
    BagSpec(
        "BT-900004",
        "S6T9QB",
        "Maleta de cuero marrón",
        "23.00",
        (
            _checked_in("MAD", 121),
            _loaded("MAD", "IB303", 119),
            EventSpec(
                _D,
                106,
                "PTY - Sala de llegadas",
                "La maleta quedó pendiente en la conexión de Madrid",
            ),
        ),
        ClaimSpec(
            ClaimType.RETRASADA,
            "Llevo dos días esperando mi maleta.",
            created_hours_ago=60,
            steps=(ClaimStep(ClaimStatus.EN_REVISION, 50),),
        ),
    ),
    BagSpec(
        "BT-900005",
        "T7V2RC",
        "Maleta plateada",
        "19.40",
        (
            _checked_in("MIA", 103),
            _loaded("MIA", "AA404", 101),
            EventSpec(_L, 96, "PTY - Sala de llegadas, banda 3"),
        ),
    ),
    BagSpec(
        "BT-900006",
        "T7V2RC",
        "Estuche de cámara",
        "6.10",
        (
            _checked_in("MIA", 103),
            _loaded("MIA", "AA404", 101),
            EventSpec(_L, 96, "PTY - Sala de llegadas, banda 3"),
            EventSpec(_E, 94, "PTY - Banda 3", "Entregada al pasajero"),
        ),
        ClaimSpec(
            ClaimType.DANADA,
            "El asa del estuche llegó rota.",
            created_hours_ago=78,
            steps=(
                ClaimStep(
                    ClaimStatus.RECHAZADO,
                    30,
                    "El daño no está cubierto por la política de la aerolínea.",
                ),
            ),
        ),
    ),
    BagSpec(
        "BT-900007",
        "U8W3SD",
        "Maleta naranja grande",
        "24.70",
        (
            _checked_in("ATL", 103),
            _loaded("ATL", "DL505", 101),
            EventSpec(_L, 94, "PTY - Sala de llegadas, banda 1"),
            EventSpec(_E, 92, "PTY - Banda 1", "Entregada al pasajero"),
        ),
        ClaimSpec(
            ClaimType.DANADA,
            "Una rueda se desprendió durante el vuelo.",
            created_hours_ago=80,
            steps=(
                ClaimStep(ClaimStatus.EN_REVISION, 70),
                ClaimStep(ClaimStatus.RESUELTO, 20, "Compensación emitida."),
            ),
        ),
    ),
    BagSpec(
        "BT-900008",
        "V9X4TE",
        "Bolso deportivo blanco",
        "11.30",
        (
            _checked_in("IAH", 93),
            _loaded("IAH", "UA606", 91),
            EventSpec(
                _X,
                70,
                "PTY - Oficina de equipaje",
                "No fue localizada tras el vuelo UA606; búsqueda en curso",
            ),
        ),
        ClaimSpec(
            ClaimType.EXTRAVIADA,
            "Mi maleta no apareció en la banda de equipaje.",
            created_hours_ago=5,
        ),
    ),
    BagSpec(
        "BT-900009",
        "W2Y5UF",
        "Maleta pequeña de cabina",
        "7.40",
        (_checked_in("PTY", 3), _loaded("PTY", "CM101", 1)),
    ),
    BagSpec(
        "BT-900010",
        "X3Z6VG",
        "Maleta roja con cinta",
        "20.10",
        (
            _checked_in("BOG", 113),
            _loaded("BOG", "AV202", 111),
            EventSpec(_L, 106, "PTY - Sala de llegadas, banda 2"),
        ),
    ),
    BagSpec(
        "BT-900011",
        "Z5B8XJ",
        "Portatrajes amarillo",
        "4.90",
        (
            _checked_in("ATL", 103),
            _loaded("ATL", "DL505", 101),
            EventSpec(_X, 94, "PTY - Oficina de equipaje", "No apareció en la banda"),
            EventSpec(
                _L,
                60,
                "PTY - Oficina de equipaje",
                "Localizada en Atlanta y reenviada a Panamá",
            ),
        ),
        ClaimSpec(
            ClaimType.EXTRAVIADA,
            "La maleta no apareció al llegar.",
            created_hours_ago=90,
            steps=(
                ClaimStep(ClaimStatus.RESUELTO, 40, "Maleta localizada y devuelta."),
            ),
        ),
    ),
    # Flagship demo ticket MAL3TA (flight CM707 PTY-MAD): three bags, three phases,
    # complete routes and no claims, so the passenger can file one live.
    BagSpec(
        "BT-910001",
        "MAL3TA",
        "Maleta rígida verde",
        "23.40",
        (
            _checked_in("PTY", 17),
            _loaded("PTY", "CM707", 15.5),
            EventSpec(
                _L,
                4.5,
                "MAD - Sala de llegadas, banda 5",
                "Maleta recibida en la banda de equipaje",
            ),
            EventSpec(_E, 3.5, "MAD - Banda 5", "Entregada al pasajero"),
        ),
    ),
    BagSpec(
        "BT-910002",
        "MAL3TA",
        "Mochila de viaje azul",
        "12.60",
        (
            _checked_in("PTY", 16.9),
            _loaded("PTY", "CM707", 15.4),
            EventSpec(
                _L,
                4.4,
                "MAD - Sala de llegadas, banda 5",
                "Maleta disponible para recoger en la banda de equipaje",
            ),
        ),
    ),
    BagSpec(
        "BT-910003",
        "MAL3TA",
        "Maleta negra con lazo rojo",
        "19.80",
        (
            _checked_in("PTY", 16.8),
            _loaded("PTY", "CM707", 15.3),
            EventSpec(
                _D,
                4,
                "MAD - Oficina de equipaje",
                "No llegó con el vuelo CM707; se inició la búsqueda",
            ),
        ),
    ),
)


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
        departure = _ago(now, spec.departure_hours_ago).replace(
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


def _ensure_tickets(
    db: Session, flights: dict[str, Flight], report: SeedReport
) -> dict[str, Ticket]:
    tickets: dict[str, Ticket] = {}
    for spec in TICKETS:
        digest = hash_cedula(spec.cedula)
        masked = mask_cedula(normalize_cedula(spec.cedula))
        ticket = ticket_repository.get_by_code(db, spec.code)
        if ticket is None:
            ticket = ticket_repository.add(
                db,
                Ticket(
                    ticket_code=spec.code,
                    passenger_name=spec.passenger_name,
                    cedula_hash=digest,
                    passport_masked=masked,
                    email=spec.email,
                    flight_id=flights[spec.flight].id,
                ),
            )
            report.tickets += 1
        elif ticket.cedula_hash != digest:  # `ID_HASH_KEY` changed since the last run
            ticket.cedula_hash = digest
            report.rehashed += 1
        if ticket.passport_masked != masked:  # rows created before migration 0003
            ticket.passport_masked = masked
            report.masked += 1
        tickets[spec.code] = ticket
    return tickets


def _notify(db: Session, notification: Notification, at: datetime) -> None:
    """Backdate a notification; it counts as delivered only if the ticket has email.

    The seed never sends SMTP messages.
    """
    notification.created_at = at
    ticket = ticket_repository.get_by_id(db, notification.ticket_id)
    notification.sent_at = at if ticket is not None and ticket.email else None


def _create_bag(
    db: Session,
    spec: BagSpec,
    ticket: Ticket,
    agent: User,
    now: datetime,
    report: SeedReport,
) -> Bag:
    bag = bag_repository.add(
        db,
        Bag(
            tag_code=spec.tag_code,
            ticket_id=ticket.id,
            description=spec.description,
            weight_kg=Decimal(spec.weight_kg) if spec.weight_kg else None,
            status=spec.route[0].status.value,
            created_at=_ago(now, spec.route[0].hours_ago),
        ),
    )
    report.bags += 1
    for index, step in enumerate(spec.route):
        at = _ago(now, step.hours_ago)
        event = bag_repository.add_event(
            db,
            BagEvent(
                bag_id=bag.id,
                status=step.status.value,
                location=step.location,
                note=step.note,
                created_by=agent.id,
                created_at=at,
            ),
        )
        report.events += 1
        if index > 0:  # the registration event does not notify (RF-03)
            bag.status = step.status.value
            _notify(
                db, notification_service.notify_bag_status_changed(db, bag, event), at
            )
            report.notifications += 1
    bag.status = spec.route[-1].status.value
    return bag


def _create_claim(
    db: Session,
    spec: ClaimSpec,
    bag: Bag,
    now: datetime,
    report: SeedReport,
) -> None:
    created_at = _ago(now, spec.created_hours_ago)
    claim = claim_repository.add(
        db,
        Claim(
            bag_id=bag.id,
            ticket_id=bag.ticket_id,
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
        tickets = _ensure_tickets(db, flights, report)
        agent = users["agent1"]
        for spec in BAGS:
            if bag_repository.get_by_tag_code(db, spec.tag_code) is not None:
                report.skipped_bags += 1
                continue
            ticket = tickets[spec.ticket]
            bag = _create_bag(db, spec, ticket, agent, now, report)
            if spec.claim is not None:
                _create_claim(db, spec.claim, bag, now, report)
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
        f"{report.tickets} tickets, "
        f"{report.bags} bags, {report.events} events, {report.claims} claims, "
        f"{report.notifications} notifications created "
        f"({report.skipped_bags} bags already present, "
        f"{report.removed_bags} removed by --reset, "
        f"{report.rehashed} tickets re-hashed, "
        f"{report.masked} passports masked)."
    )
    print(f"Demo staff accounts: <key>@{_DOMAIN} with the demo password (see README).")
    print(
        "Demo tickets (PUBLIC fictitious data; the ID document is stored only hashed):"
    )
    for ticket in TICKETS:
        print(f"  {ticket.code}  {ticket.cedula:<11}  {ticket.passenger_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
