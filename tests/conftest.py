"""Shared fixtures: in-memory SQLite database and FastAPI test client."""

import os

# Settings must be defined before the application modules are imported.
os.environ["JWT_SECRET"] = "test-only-secret-not-for-production-0123456789"
os.environ["ID_HASH_KEY"] = "test-only-id-hash-key-not-for-production-9876543210"
os.environ["DATABASE_URL"] = "sqlite://"

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, create_engine, event  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401
from app.core import security  # noqa: E402
from app.core.database import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.base import Base  # noqa: E402

# Cheap bcrypt cost keeps the suite fast; production uses the passlib default.
security._pwd_context.update(bcrypt__rounds=4)


@pytest.fixture
def engine() -> Iterator[Engine]:
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(eng, "connect")
    def _fk_on(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    application = create_app()

    def _override_get_db() -> Iterator[Session]:
        yield db

    application.dependency_overrides[get_db] = _override_get_db
    with TestClient(application) as test_client:
        yield test_client


DEFAULT_PASSWORD = "Segura1234"


@pytest.fixture
def make_user(db: Session):
    """Factory that persists a user with the given role and returns it."""
    from app.core.security import hash_password
    from app.models import User

    def _make(
        role: str = "agent",
        email: str | None = None,
        name: str = "Test User",
        password: str = DEFAULT_PASSWORD,
    ) -> User:
        user = User(
            name=name,
            email=email or f"{role}-{db.query(User).count() + 1}@example.com",
            password_hash=hash_password(password),
            role=role,
        )
        db.add(user)
        db.commit()
        return user

    return _make


@pytest.fixture
def auth_headers():
    """Build an Authorization header for a user."""
    from app.core.security import create_access_token

    def _headers(user) -> dict[str, str]:
        token = create_access_token(user.id, user.role)
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.fixture
def ticket_headers():
    """Build an Authorization header with a ticket token (`typ = ticket`)."""
    from app.core.security import create_ticket_token

    def _headers(ticket, minutes: int | None = None) -> dict[str, str]:
        token = create_ticket_token(ticket.id, expires_minutes=minutes)
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.fixture
def make_flight(db: Session):
    """Factory that persists a flight and returns it."""
    from datetime import UTC, datetime

    from app.models import Flight

    def _make(
        number: str = "CM123",
        departure_at: datetime | None = None,
        origin: str = "PTY",
        destination: str = "MIA",
    ) -> Flight:
        flight = Flight(
            number=number,
            origin=origin,
            destination=destination,
            departure_at=departure_at or datetime(2026, 12, 4, 10, 0, tzinfo=UTC),
        )
        db.add(flight)
        db.commit()
        return flight

    return _make


DEFAULT_CEDULA = "PA1234567"
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


@pytest.fixture
def make_ticket(db: Session, make_flight):
    """Factory that persists a ticket (with its flight) and returns it.

    `cedula` is the clear ID document used to compute `cedula_hash`.
    """
    from app.core.tickets import hash_cedula, mask_cedula, normalize_cedula
    from app.models import Ticket

    counter = {"n": 0}

    def _make(
        ticket_code: str | None = None,
        flight=None,
        passenger_name: str = "Ana Perez",
        cedula: str = DEFAULT_CEDULA,
        email: str | None = None,
        masked: bool = True,
    ) -> Ticket:
        counter["n"] += 1
        n = counter["n"]
        code = ticket_code or "".join(
            [
                "Q",
                _CODE_ALPHABET[n // 1024 % 32],
                _CODE_ALPHABET[n // 32 % 32],
                _CODE_ALPHABET[n % 32],
                "K",
                "M",
            ]
        )
        ticket = Ticket(
            ticket_code=code,
            passenger_name=passenger_name,
            cedula_hash=hash_cedula(cedula),
            passport_masked=(mask_cedula(normalize_cedula(cedula)) if masked else None),
            email=email,
            flight_id=(flight or make_flight(f"CM{n:03d}")).id,
        )
        db.add(ticket)
        db.commit()
        return ticket

    return _make


@pytest.fixture
def make_bag(db: Session, make_ticket):
    """Factory that persists a bag of a ticket (a new ticket when none is given)."""
    from app.models import Bag

    counter = {"n": 0}

    def _make(ticket=None, status: str = "registrado", tag_code: str | None = None):
        counter["n"] += 1
        bag = Bag(
            tag_code=tag_code or f"BT-{counter['n']:06d}",
            ticket_id=(ticket or make_ticket()).id,
            description="Test suitcase",
            status=status,
        )
        db.add(bag)
        db.commit()
        return bag

    return _make


@pytest.fixture
def make_claim(db: Session, make_bag, make_ticket):
    """Factory that persists a claim on a new bag of the ticket."""
    from datetime import UTC, datetime, timedelta

    from app.models import Claim

    def _make(
        ticket=None,
        bag_status: str = "retrasado",
        type_: str = "retrasada",
        status: str = "abierto",
        age_hours: float = 0,
        **extra,
    ) -> Claim:
        ticket = ticket or make_ticket()
        bag = make_bag(ticket, status=bag_status)
        closed = status in {"resuelto", "rechazado"}
        claim = Claim(
            bag_id=bag.id,
            ticket_id=ticket.id,
            type=type_,
            description="Claim text",
            status=status,
            created_at=datetime.now(UTC) - timedelta(hours=age_hours),
            resolved_at=datetime.now(UTC) if closed else None,
            **extra,
        )
        db.add(claim)
        db.commit()
        return claim

    return _make


@pytest.fixture(autouse=True)
def _fresh_lookup_limiter():
    """Every test starts with empty failure counters (the limiter is process-wide)."""
    from app.services.lookup_limiter import get_lookup_limiter

    get_lookup_limiter.cache_clear()
    yield
    get_lookup_limiter.cache_clear()


class FakeClock:
    """Manual monotonic clock for the lookup limiter."""

    def __init__(self, now: float = 1_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def limiter(client: TestClient, clock: FakeClock):
    """A limiter with the default parameters and a manual clock, used by the app."""
    from app.services.lookup_limiter import LookupLimiter, get_lookup_limiter

    instance = LookupLimiter(
        max_failures_per_ip=10,
        max_failures_per_ticket=5,
        window_seconds=900,
        lockout_seconds=900,
        clock=clock,
    )
    client.app.dependency_overrides[get_lookup_limiter] = lambda: instance
    return instance


@pytest.fixture(autouse=True)
def outbox(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, str]]:
    """Replace the SMTP boundary so no test needs a live mail server.

    Each sent message is recorded as a dict with `to`, `subject` and `body`.
    """
    from app.services import mailer

    sent: list[dict[str, str]] = []

    def _fake_send(to_address: str, subject: str, body: str) -> None:
        sent.append({"to": to_address, "subject": subject, "body": body})

    monkeypatch.setattr(mailer, "send_email", _fake_send)
    return sent
