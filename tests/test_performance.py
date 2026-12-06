"""Performance check (non-functional requirement, PRD section 14).

Main endpoints are called against data loaded by `app.seed` into a temporary SQLite
database file. Each endpoint is measured several times with `time.perf_counter` and
the median must stay below 500 ms. The bound is deliberately generous (a laptop with
SQLite normally answers in a few milliseconds) so the test does not flake on a slow
CI runner. Login is measured with the production bcrypt cost, not the cheap one the
rest of the suite uses.
"""

import statistics
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app import seed
from app.core import security
from app.core.database import get_db
from app.main import create_app
from app.models.base import Base

pytestmark = pytest.mark.performance

BOUND_SECONDS = 0.5
RUNS = 7
PRODUCTION_BCRYPT_ROUNDS = 12  # passlib default; conftest lowers it for speed


@pytest.fixture
def seeded_client(tmp_path: Path) -> Iterator[TestClient]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'perf.db'}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    security._pwd_context.update(bcrypt__rounds=PRODUCTION_BCRYPT_ROUNDS)
    try:
        with factory() as session:
            seed.run(session)

        application = create_app()

        def _get_db() -> Iterator[Session]:
            session = factory()
            try:
                yield session
            finally:
                session.close()

        application.dependency_overrides[get_db] = _get_db
        with TestClient(application) as client:
            yield client
    finally:
        security._pwd_context.update(bcrypt__rounds=4)
        engine.dispose()


def _login(client: TestClient, key: str) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": f"{key}@example.com", "password": seed.DEMO_PASSWORD},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _median_seconds(call) -> float:
    call()  # warm-up, excluded from the measurement
    samples = []
    for _ in range(RUNS):
        started = time.perf_counter()
        response = call()
        samples.append(time.perf_counter() - started)
        assert response.status_code == 200
    median = statistics.median(samples)
    print(f"median over {RUNS} runs: {median * 1000:.1f} ms")
    return median


def test_login_median_is_under_500_ms(seeded_client: TestClient) -> None:
    body = {"email": "agent1@example.com", "password": seed.DEMO_PASSWORD}
    median = _median_seconds(
        lambda: seeded_client.post("/api/v1/auth/login", json=body)
    )
    assert median < BOUND_SECONDS


@pytest.mark.parametrize(
    ("path", "role"),
    [
        ("/api/v1/bags", "agent1"),
        ("/api/v1/bags", "agent2"),
        ("/api/v1/claims", "agent1"),
        ("/api/v1/claims", "agent2"),
        ("/api/v1/notifications", "agent1"),
        ("/api/v1/dashboard", "supervisor"),
    ],
)
def test_main_endpoints_median_is_under_500_ms(
    seeded_client: TestClient, path: str, role: str
) -> None:
    headers = _login(seeded_client, role)
    median = _median_seconds(lambda: seeded_client.get(path, headers=headers))
    print(f"{path} as {role}")
    assert median < BOUND_SECONDS
