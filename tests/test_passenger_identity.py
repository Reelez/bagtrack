"""Issue #96: staff see the passenger name, purchase code and masked passport."""

import logging

from fastapi.testclient import TestClient

CLAIMS = "/api/v1/claims"
BAGS = "/api/v1/bags"
FULL_PASSPORT = "PA1234567"


def test_claim_detail_exposes_the_masked_passport_and_never_the_full_one(
    client: TestClient, make_user, make_ticket, make_claim, auth_headers
) -> None:
    ticket = make_ticket("Q4K7MZ", passenger_name="Ana Perez", cedula=FULL_PASSPORT)
    claim = make_claim(ticket)
    headers = auth_headers(make_user("agent"))

    for url in (f"{CLAIMS}/{claim.id}", CLAIMS):
        response = client.get(url, headers=headers)
        body = response.json()
        item = body[0] if isinstance(body, list) else body
        assert item["ticket_code"] == "Q4K7MZ"
        assert item["passenger_name"] == "Ana Perez"
        assert item["passenger_document"] == "*****4567"
        assert FULL_PASSPORT not in response.text
        assert "cedula" not in response.text


def test_claim_detail_passport_is_null_before_the_backfill(
    client: TestClient, make_user, make_ticket, make_claim, auth_headers
) -> None:
    claim = make_claim(make_ticket(masked=False))
    response = client.get(
        f"{CLAIMS}/{claim.id}", headers=auth_headers(make_user("supervisor"))
    )
    assert response.status_code == 200
    assert response.json()["passenger_document"] is None


def test_bag_detail_and_list_expose_the_masked_passport(
    client: TestClient, make_user, make_ticket, make_bag, auth_headers
) -> None:
    ticket = make_ticket("AAAAAA", passenger_name="Ana Perez", cedula=FULL_PASSPORT)
    bag = make_bag(ticket)
    headers = auth_headers(make_user("agent"))

    detail = client.get(f"{BAGS}/{bag.id}", headers=headers)
    listing = client.get(BAGS, headers=headers)

    assert detail.json()["passenger_document"] == "*****4567"
    assert detail.json()["ticket_code"] == "AAAAAA"
    assert listing.json()[0]["passenger_document"] == "*****4567"
    assert FULL_PASSPORT not in detail.text + listing.text


def test_bag_detail_passport_is_null_before_the_backfill(
    client: TestClient, make_user, make_ticket, make_bag, auth_headers
) -> None:
    bag = make_bag(make_ticket(masked=False))
    response = client.get(f"{BAGS}/{bag.id}", headers=auth_headers(make_user("agent")))
    assert response.json()["passenger_document"] is None


def test_full_passport_is_not_logged(
    client: TestClient, make_user, make_ticket, make_claim, auth_headers, caplog
) -> None:
    claim = make_claim(make_ticket(cedula=FULL_PASSPORT))
    with caplog.at_level(logging.DEBUG):
        client.get(f"{CLAIMS}/{claim.id}", headers=auth_headers(make_user("agent")))
    assert FULL_PASSPORT not in caplog.text


def test_public_tracking_contract_does_not_expose_the_passport() -> None:
    from app.schemas.tracking import TicketSummaryOut

    assert "passenger_document" not in TicketSummaryOut.model_fields
