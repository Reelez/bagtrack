"""RF-06: passenger views own claims (BR-04). Staff visibility of all claims."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Claim

URL = "/api/v1/claims"


@pytest.fixture
def make_claim(db: Session, make_bag):
    def _make(
        passenger,
        bag_status: str = "retrasado",
        type_: str = "retrasada",
        status: str = "abierto",
        age_hours: float = 0,
        **extra,
    ) -> Claim:
        bag = make_bag(passenger, status=bag_status)
        closed = status in {"resuelto", "rechazado"}
        claim = Claim(
            bag_id=bag.id,
            claimant_id=passenger.id,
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


def test_passenger_lists_only_own_claims_newest_first(
    client: TestClient, make_user, make_claim, auth_headers
) -> None:
    ana = make_user("passenger")
    luis = make_user("passenger")
    old = make_claim(ana, age_hours=5)
    new = make_claim(ana, age_hours=1)
    make_claim(luis)
    response = client.get(URL, headers=auth_headers(ana))
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [new.id, old.id]


def test_response_includes_status_type_description_and_resolution_note(
    client: TestClient, make_user, make_claim, auth_headers
) -> None:
    ana = make_user("passenger")
    claim = make_claim(
        ana,
        bag_status="extraviado",
        type_="extraviada",
        status="resuelto",
        resolution_note="Delivered at home.",
    )
    response = client.get(f"{URL}/{claim.id}", headers=auth_headers(ana))
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "resuelto"
    assert body["type"] == "extraviada"
    assert body["description"] == "Claim text"
    assert body["resolution_note"] == "Delivered at home."
    assert body["resolved_at"] is not None
    assert body["is_overdue"] is False
    assert set(body) == {
        "id",
        "bag_id",
        "bag_tag_code",
        "claimant_id",
        "type",
        "description",
        "status",
        "resolution_note",
        "created_at",
        "resolved_at",
        "is_overdue",
    }


def test_open_claim_older_than_48_hours_is_flagged_overdue(
    client: TestClient, make_user, make_claim, auth_headers
) -> None:
    ana = make_user("passenger")
    claim = make_claim(ana, age_hours=49)
    response = client.get(f"{URL}/{claim.id}", headers=auth_headers(ana))
    assert response.json()["is_overdue"] is True


def test_br04_passenger_gets_404_for_another_passengers_claim(
    client: TestClient, make_user, make_claim, auth_headers
) -> None:
    ana = make_user("passenger")
    luis = make_user("passenger")
    claim = make_claim(luis)
    response = client.get(f"{URL}/{claim.id}", headers=auth_headers(ana))
    assert response.status_code == 404


def test_missing_claim_returns_404_with_same_body_as_foreign_claim(
    client: TestClient, make_user, make_claim, auth_headers
) -> None:
    ana = make_user("passenger")
    foreign = make_claim(make_user("passenger"))
    headers = auth_headers(ana)
    missing = client.get(f"{URL}/9999", headers=headers)
    other = client.get(f"{URL}/{foreign.id}", headers=headers)
    assert missing.status_code == other.status_code == 404
    assert missing.json() == other.json()


@pytest.mark.parametrize("role", ["agent", "supervisor"])
def test_staff_sees_every_claim_and_detail(
    client: TestClient, make_user, make_claim, auth_headers, role: str
) -> None:
    claim_a = make_claim(make_user("passenger"))
    claim_b = make_claim(make_user("passenger"))
    staff = make_user(role)
    listing = client.get(URL, headers=auth_headers(staff))
    assert {item["id"] for item in listing.json()} == {claim_a.id, claim_b.id}
    detail = client.get(f"{URL}/{claim_a.id}", headers=auth_headers(staff))
    assert detail.status_code == 200


def test_empty_list_returns_empty_array(
    client: TestClient, make_user, auth_headers
) -> None:
    response = client.get(URL, headers=auth_headers(make_user("passenger")))
    assert response.status_code == 200
    assert response.json() == []


def test_pagination_limit_and_offset(
    client: TestClient, make_user, make_claim, auth_headers
) -> None:
    ana = make_user("passenger")
    claims = [make_claim(ana, age_hours=h) for h in (3, 2, 1)]  # oldest first
    headers = auth_headers(ana)
    page = client.get(URL, params={"limit": 1, "offset": 1}, headers=headers).json()
    assert [item["id"] for item in page] == [claims[1].id]


@pytest.mark.parametrize(
    "params", [{"limit": 0}, {"limit": 201}, {"offset": -1}, {"limit": "x"}]
)
def test_invalid_pagination_returns_422(
    client: TestClient, make_user, auth_headers, params: dict
) -> None:
    response = client.get(
        URL, params=params, headers=auth_headers(make_user("passenger"))
    )
    assert response.status_code == 422


def test_requests_without_token_return_401(client: TestClient) -> None:
    assert client.get(URL).status_code == 401
    assert client.get(f"{URL}/1").status_code == 401
