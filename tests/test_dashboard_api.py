"""RF-10: supervisor dashboard (BR-08, BR-10; CA-05, CA-08)."""

import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Bag, Claim
from app.services import dashboard_service

URL = "/api/v1/dashboard"
BAG_STATUSES = {
    "registrado",
    "en_transito",
    "retrasado",
    "llegado",
    "entregado",
    "extraviado",
}
CLAIM_STATUSES = {"abierto", "en_revision", "resuelto", "rechazado"}


def _get(client: TestClient, user, auth_headers):
    return client.get(URL, headers=auth_headers(user))


def test_ca_08_ticket_token_gets_401(
    client: TestClient, make_ticket, ticket_headers
) -> None:
    response = client.get(URL, headers=ticket_headers(make_ticket()))
    assert response.status_code == 401


def test_requires_authentication_returns_401(client: TestClient) -> None:
    assert client.get(URL).status_code == 401


@pytest.mark.parametrize("role", ["agent"])
def test_ca_08_non_supervisor_roles_get_403(
    client: TestClient, make_user, auth_headers, role: str
) -> None:
    user = make_user(role)
    assert _get(client, user, auth_headers).status_code == 403


def test_empty_database_returns_every_status_key_with_zero(
    client: TestClient, make_user, auth_headers
) -> None:
    body = _get(client, make_user("supervisor"), auth_headers).json()

    assert body["bags_by_status"] == dict.fromkeys(BAG_STATUSES, 0)
    assert body["claims_by_status"] == dict.fromkeys(CLAIM_STATUSES, 0)
    assert body["open_claims"] == 0
    assert body["overdue_claims"] == {"count": 0, "items": []}
    assert body["generated_at"].endswith("Z")


def test_totals_by_status_and_open_claims(
    client: TestClient, make_user, make_ticket, auth_headers, make_bag, make_claim
) -> None:
    ana = make_ticket()
    make_bag(ana, status="registrado")
    make_bag(ana, status="registrado")
    make_bag(ana, status="en_transito")
    make_claim(ana, status="abierto")
    make_claim(ana, status="en_revision")
    make_claim(ana, status="resuelto", resolution_note="Done.")
    make_claim(ana, status="rechazado", resolution_note="No grounds.")

    body = _get(client, make_user("supervisor"), auth_headers).json()

    assert body["bags_by_status"]["registrado"] == 2
    assert body["bags_by_status"]["en_transito"] == 1
    # make_claim creates one bag per claim in `retrasado`.
    assert body["bags_by_status"]["retrasado"] == 4
    assert body["claims_by_status"] == {
        "abierto": 1,
        "en_revision": 1,
        "resuelto": 1,
        "rechazado": 1,
    }
    assert body["open_claims"] == 2
    assert body["overdue_claims"]["count"] == 0


def test_ca_05_claim_open_over_48_hours_is_listed_as_overdue(
    client: TestClient, make_user, make_ticket, auth_headers, make_claim
) -> None:
    ana = make_ticket()
    old = make_claim(ana, status="abierto", age_hours=77.5)
    make_claim(ana, status="abierto", age_hours=2)

    body = _get(client, make_user("supervisor"), auth_headers).json()

    overdue = body["overdue_claims"]
    assert overdue["count"] == 1
    item = overdue["items"][0]
    assert item["id"] == old.id
    assert item["bag_id"] == old.bag_id
    assert item["bag_tag_code"] == old.bag.tag_code
    assert item["type"] == "retrasada"
    assert item["status"] == "abierto"
    assert item["hours_open"] == 77
    assert item["created_at"].endswith("Z")
    assert body["open_claims"] == 2


def test_overdue_includes_en_revision_but_never_final_claims(
    client: TestClient, make_user, make_ticket, auth_headers, make_claim
) -> None:
    ana = make_ticket()
    review = make_claim(ana, status="en_revision", age_hours=60)
    make_claim(ana, status="resuelto", age_hours=100, resolution_note="Done.")
    make_claim(ana, status="rechazado", age_hours=100, resolution_note="No.")

    body = _get(client, make_user("supervisor"), auth_headers).json()

    assert [i["id"] for i in body["overdue_claims"]["items"]] == [review.id]


def test_overdue_items_are_ordered_oldest_first(
    client: TestClient, make_user, make_ticket, auth_headers, make_claim
) -> None:
    ana = make_ticket()
    newer = make_claim(ana, age_hours=50)
    oldest = make_claim(ana, age_hours=120)
    middle = make_claim(ana, age_hours=80)

    body = _get(client, make_user("supervisor"), auth_headers).json()

    assert [i["id"] for i in body["overdue_claims"]["items"]] == [
        oldest.id,
        middle.id,
        newer.id,
    ]


# The 48-hour threshold is checked with an injected clock (BR-08).
NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


@pytest.fixture
def boundary_claims(db: Session, make_ticket, make_bag):
    ana = make_ticket()
    claims = {}
    for name, age in {
        "exactly_48h": timedelta(hours=48),
        "just_over": timedelta(hours=48, seconds=1),
        "just_under": timedelta(hours=47, minutes=59, seconds=59),
    }.items():
        bag = make_bag(ana, status="retrasado")
        claim = Claim(
            bag_id=bag.id,
            ticket_id=ana.id,
            type="retrasada",
            description="Claim text",
            status="abierto",
            created_at=NOW - age,
        )
        db.add(claim)
        db.commit()
        claims[name] = claim
    return claims


def test_threshold_is_strictly_more_than_48_hours(db: Session, boundary_claims) -> None:
    result = dashboard_service.get_dashboard(db, now=NOW)

    ids = [item.id for item in result.overdue_claims.items]
    assert ids == [boundary_claims["just_over"].id]
    assert result.generated_at == NOW


def test_advancing_the_clock_makes_a_claim_overdue(
    db: Session, boundary_claims
) -> None:
    just_under = boundary_claims["just_under"].id

    before = dashboard_service.get_dashboard(db, now=NOW)
    after = dashboard_service.get_dashboard(db, now=NOW + timedelta(seconds=2))

    assert just_under not in [i.id for i in before.overdue_claims.items]
    assert just_under in [i.id for i in after.overdue_claims.items]


def test_naive_clock_is_treated_as_utc(db: Session, boundary_claims) -> None:
    result = dashboard_service.get_dashboard(db, now=NOW.replace(tzinfo=None))
    assert result.overdue_claims.count == 1


def test_dashboard_responds_under_500_ms_with_simulated_volume(
    client: TestClient, db: Session, make_user, make_ticket, auth_headers
) -> None:
    ana = make_ticket()
    statuses = sorted(BAG_STATUSES)
    now = datetime.now(UTC)
    bags = [
        Bag(
            tag_code=f"BT-{n:06d}",
            ticket_id=ana.id,
            description="Bulk suitcase",
            status=statuses[n % len(statuses)],
        )
        for n in range(1, 501)
    ]
    db.add_all(bags)
    db.flush()
    # Closed claims first so the BR-06 partial index allows one open per bag.
    db.add_all(
        Claim(
            bag_id=bag.id,
            ticket_id=ana.id,
            type="retrasada",
            description="Claim text",
            status="abierto" if i % 2 else "rechazado",
            resolution_note=None if i % 2 else "No grounds.",
            created_at=now - timedelta(hours=i),
            resolved_at=None if i % 2 else now,
        )
        for i, bag in enumerate(bags[:300])
    )
    db.commit()
    headers = auth_headers(make_user("supervisor"))

    started = time.perf_counter()
    response = client.get(URL, headers=headers)
    elapsed = time.perf_counter() - started

    assert response.status_code == 200
    assert sum(response.json()["bags_by_status"].values()) == 500
    assert elapsed < 0.5
