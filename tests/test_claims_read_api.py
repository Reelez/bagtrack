"""RF-06, RF-07: staff view of claims (ticket and passenger shown, BR-04 in #83)."""

import pytest
from fastapi.testclient import TestClient

URL = "/api/v1/claims"


def test_staff_lists_every_claim_newest_first(
    client: TestClient, make_user, make_ticket, make_claim, auth_headers
) -> None:
    ana = make_ticket()
    luis = make_ticket()
    old = make_claim(ana, age_hours=5)
    new = make_claim(ana, age_hours=1)
    other = make_claim(luis, age_hours=3)
    response = client.get(URL, headers=auth_headers(make_user("agent")))
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [new.id, other.id, old.id]


def test_response_includes_status_type_description_ticket_and_resolution_note(
    client: TestClient, make_user, make_ticket, make_claim, auth_headers
) -> None:
    ticket = make_ticket("Q4K7MZ", passenger_name="Ana Perez")
    claim = make_claim(
        ticket,
        bag_status="extraviado",
        type_="extraviada",
        status="resuelto",
        resolution_note="Delivered at home.",
    )
    response = client.get(
        f"{URL}/{claim.id}", headers=auth_headers(make_user("supervisor"))
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "resuelto"
    assert body["type"] == "extraviada"
    assert body["description"] == "Claim text"
    assert body["resolution_note"] == "Delivered at home."
    assert body["resolved_at"] is not None
    assert body["is_overdue"] is False
    assert body["ticket_code"] == "Q4K7MZ"
    assert body["passenger_name"] == "Ana Perez"
    assert set(body) == {
        "id",
        "bag_id",
        "bag_tag_code",
        "ticket_code",
        "passenger_name",
        "passenger_document",
        "type",
        "description",
        "status",
        "resolution_note",
        "created_at",
        "resolved_at",
        "is_overdue",
    }


def test_open_claim_older_than_48_hours_is_flagged_overdue(
    client: TestClient, make_user, make_ticket, make_claim, auth_headers
) -> None:
    claim = make_claim(make_ticket(), age_hours=49)
    response = client.get(f"{URL}/{claim.id}", headers=auth_headers(make_user("agent")))
    assert response.json()["is_overdue"] is True


def test_missing_claim_returns_404(client: TestClient, make_user, auth_headers) -> None:
    response = client.get(f"{URL}/9999", headers=auth_headers(make_user("agent")))
    assert response.status_code == 404


@pytest.mark.parametrize("role", ["agent", "supervisor"])
def test_both_staff_roles_see_every_claim_and_detail(
    client: TestClient, make_user, make_ticket, make_claim, auth_headers, role: str
) -> None:
    claim_a = make_claim(make_ticket())
    claim_b = make_claim(make_ticket())
    staff = make_user(role)
    listing = client.get(URL, headers=auth_headers(staff))
    assert {item["id"] for item in listing.json()} == {claim_a.id, claim_b.id}
    detail = client.get(f"{URL}/{claim_a.id}", headers=auth_headers(staff))
    assert detail.status_code == 200


def test_empty_list_returns_empty_array(
    client: TestClient, make_user, auth_headers
) -> None:
    response = client.get(URL, headers=auth_headers(make_user("agent")))
    assert response.status_code == 200
    assert response.json() == []


def test_pagination_limit_and_offset(
    client: TestClient, make_user, make_ticket, make_claim, auth_headers
) -> None:
    ticket = make_ticket()
    claims = [make_claim(ticket, age_hours=h) for h in (3, 2, 1)]  # oldest first
    headers = auth_headers(make_user("agent"))
    page = client.get(URL, params={"limit": 1, "offset": 1}, headers=headers).json()
    assert [item["id"] for item in page] == [claims[1].id]


@pytest.mark.parametrize(
    "params", [{"limit": 0}, {"limit": 201}, {"offset": -1}, {"limit": "x"}]
)
def test_invalid_pagination_returns_422(
    client: TestClient, make_user, auth_headers, params: dict
) -> None:
    response = client.get(URL, params=params, headers=auth_headers(make_user("agent")))
    assert response.status_code == 422


def test_requests_without_token_return_401(client: TestClient) -> None:
    assert client.get(URL).status_code == 401
    assert client.get(f"{URL}/1").status_code == 401


def test_ticket_token_gets_401_on_claim_reads(
    client: TestClient, make_ticket, make_claim, ticket_headers
) -> None:
    ticket = make_ticket()
    claim = make_claim(ticket)
    headers = ticket_headers(ticket)
    assert client.get(URL, headers=headers).status_code == 401
    assert client.get(f"{URL}/{claim.id}", headers=headers).status_code == 401


def test_repository_filters_claims_by_ticket(db, make_ticket, make_claim) -> None:
    from app.repositories import claim_repository

    mine = make_ticket()
    other = make_ticket()
    claim = make_claim(mine)
    make_claim(other)
    listed = claim_repository.list_claims(db, ticket_id=mine.id)
    assert [item.id for item in listed] == [claim.id]
