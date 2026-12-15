"""RF-02: staff ticket lookup before registering a bag (ADR-0009)."""

import pytest
from fastapi.testclient import TestClient

URL = "/api/v1/tickets"


@pytest.fixture
def ticket(make_ticket, make_flight):
    flight = make_flight("CM123")
    return make_ticket(
        "Q4K7MZ", flight=flight, passenger_name="Ana Perez", email="ana@example.com"
    )


@pytest.mark.parametrize("role", ["agent", "supervisor"])
def test_staff_reads_a_ticket(
    client: TestClient, ticket, make_user, auth_headers, role: str
) -> None:
    response = client.get(f"{URL}/Q4K7MZ", headers=auth_headers(make_user(role)))
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "id",
        "ticket_code",
        "passenger_name",
        "email",
        "flight",
        "created_at",
    }
    assert body["ticket_code"] == "Q4K7MZ"
    assert body["passenger_name"] == "Ana Perez"
    assert body["email"] == "ana@example.com"
    assert body["flight"]["number"] == "CM123"
    assert body["flight"]["departure_at"].endswith("Z")


def test_ticket_without_email_returns_null(
    client: TestClient, make_ticket, make_user, auth_headers
) -> None:
    make_ticket("AAAAAA", email=None)
    response = client.get(f"{URL}/AAAAAA", headers=auth_headers(make_user("agent")))
    assert response.json()["email"] is None


def test_response_never_contains_the_id_document_or_its_hash(
    client: TestClient, ticket, make_user, auth_headers
) -> None:
    response = client.get(f"{URL}/Q4K7MZ", headers=auth_headers(make_user("agent")))
    assert ticket.cedula_hash not in response.text
    assert "cedula" not in response.text
    assert "PA1234567" not in response.text


@pytest.mark.parametrize("code", ["q4k7mz", "q4k-7mz", "Q4K%207MZ", "Q-4-K-7-M-Z"])
def test_code_is_normalized(
    client: TestClient, ticket, make_user, auth_headers, code: str
) -> None:
    response = client.get(f"{URL}/{code}", headers=auth_headers(make_user("agent")))
    assert response.status_code == 200
    assert response.json()["ticket_code"] == "Q4K7MZ"


def test_unknown_ticket_returns_404(
    client: TestClient, ticket, make_user, auth_headers
) -> None:
    response = client.get(f"{URL}/ZZZZZZ", headers=auth_headers(make_user("agent")))
    assert response.status_code == 404


@pytest.mark.parametrize(
    "code", ["ABC", "Q4K7M0", "Q4K7MZQ4K7MZQ4K7MZQ4K7MZ", "!!!!!!"]
)
def test_malformed_code_returns_422(
    client: TestClient, make_user, auth_headers, code: str
) -> None:
    response = client.get(f"{URL}/{code}", headers=auth_headers(make_user("agent")))
    assert response.status_code == 422


def test_requires_staff_authentication(
    client: TestClient, ticket, ticket_headers
) -> None:
    assert client.get(f"{URL}/Q4K7MZ").status_code == 401
    assert (
        client.get(f"{URL}/Q4K7MZ", headers=ticket_headers(ticket)).status_code == 401
    )
