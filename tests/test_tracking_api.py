"""Public ticket tracking API (ADR-0009): lookup, token isolation and BR-04/11/12."""

import logging
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models import BagEvent, Claim, Notification, User

CEDULA = "PA1234567"
LOOKUP = "/api/v1/tracking/lookup"
NOT_FOUND_BODY = {
    "detail": (
        "No encontramos una compra con ese ID de compra y ese número de pasaporte."
    )
}


def _lookup(client: TestClient, code: str, cedula: str = CEDULA):
    return client.post(LOOKUP, json={"ticket_code": code, "cedula": cedula})


def _make_staff(db: Session) -> User:
    user = User(
        email="events@example.com",
        name="Events Agent",
        password_hash=hash_password("x" * 12),
        role="agent",
    )
    db.add(user)
    db.commit()
    return user


def _add_event(db: Session, bag, status: str, location: str, minutes: int) -> None:
    staff = db.query(User).first() or _make_staff(db)
    db.add(
        BagEvent(
            bag_id=bag.id,
            created_by=staff.id,
            status=status,
            location=location,
            created_at=datetime.now(UTC) + timedelta(minutes=minutes),
        )
    )
    db.commit()


@pytest.fixture
def ticket(make_ticket):
    return make_ticket(ticket_code="K7ANA2", cedula=CEDULA, email="ana@example.com")


# CA-11 ---------------------------------------------------------------------


def test_ca11_lookup_returns_token_summary_and_bags(client, db, ticket, make_bag):
    bag = make_bag(ticket, status="retrasado")
    _add_event(db, bag, "retrasado", "MIA - Banda 4", 1)

    response = _lookup(client, "K7ANA2")

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 1800
    claims = jwt.get_unverified_claims(body["access_token"])
    assert claims["typ"] == "ticket" and claims["sub"] == str(ticket.id)
    assert body["ticket"]["ticket_code"] == "K7ANA2"
    assert body["ticket"]["passenger_name"] == "Ana Perez"
    assert body["ticket"]["email_notifications"] is True
    assert body["ticket"]["flight"]["number"] == ticket.flight.number
    assert [b["id"] for b in body["bags"]] == [bag.id]
    assert body["bags"][0]["current_location"] == "MIA - Banda 4"
    assert body["bags"][0]["open_claim_id"] is None
    text = response.text
    assert "cedula" not in text and "ana@example.com" not in text


@pytest.mark.parametrize(
    ("code", "cedula"),
    [
        ("k7-ana2", "PA 123 4567"),
        (" K7ANA2 ", "PA–123–4567"),
        ("k7ana2", "PA-123-4567"),
    ],
)
def test_ca11_lookup_accepts_lowercase_spaces_and_hyphens(client, ticket, code, cedula):
    assert _lookup(client, code, cedula).status_code == 200


def test_lookup_matches_a_ticket_registered_with_a_passport_number(client, make_ticket):
    make_ticket(ticket_code="P4SPT2", cedula="PA1234567")
    for raw in ("PA1234567", "pa-123 4567"):
        assert _lookup(client, "P4SPT2", raw).status_code == 200


def test_ca11_lookup_of_a_ticket_without_bags_returns_empty_list(client, ticket):
    assert _lookup(client, "K7ANA2").json()["bags"] == []


def test_lookup_flags_ticket_without_email(client, make_ticket):
    make_ticket(ticket_code="L8LUS2", cedula=CEDULA)
    body = _lookup(client, "L8LUS2").json()
    assert body["ticket"]["email_notifications"] is False


def test_lookup_lists_bags_oldest_first_with_open_claim_id(
    client, db, ticket, make_bag, make_claim
):
    first = make_bag(ticket, status="llegado")
    claim = make_claim(ticket, bag_status="retrasado")
    body = _lookup(client, "K7ANA2").json()
    assert [b["id"] for b in body["bags"]][0] == first.id
    by_id = {b["id"]: b for b in body["bags"]}
    assert by_id[claim.bag_id]["open_claim_id"] == claim.id
    assert by_id[first.id]["open_claim_id"] is None
    assert by_id[first.id]["current_location"] is None


# CA-12 ---------------------------------------------------------------------


def test_ca12_unknown_code_and_wrong_cedula_give_identical_404(client, ticket):
    unknown = _lookup(client, "ZZZZZZ")
    wrong = _lookup(client, "K7ANA2", "9-999-9999")
    assert unknown.status_code == wrong.status_code == 404
    assert unknown.content == wrong.content
    assert unknown.json() == NOT_FOUND_BODY
    assert unknown.headers.get("content-type") == wrong.headers.get("content-type")


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"ticket_code": "K7ANA2"},
        {"cedula": CEDULA},
        {"ticket_code": "K7ANI2", "cedula": CEDULA},  # I is outside the alphabet
        {"ticket_code": "K7ANA", "cedula": CEDULA},
        {"ticket_code": "K7ANA2", "cedula": "12"},
        {"ticket_code": "K7ANA2", "cedula": "x" * 41},
        {"ticket_code": "K7ANA2", "cedula": 12345678},
    ],
)
def test_lookup_format_errors_are_422_and_do_not_count_as_failures(
    client, limiter, ticket, payload
):
    for _ in range(12):
        assert client.post(LOOKUP, json=payload).status_code == 422
    assert limiter.size() == 0
    assert _lookup(client, "K7ANA2").status_code == 200


def test_lookup_422_body_never_echoes_the_cedula(client):
    secret = "SECRETCEDULA-1234"
    response = client.post(LOOKUP, json={"ticket_code": "BAD", "cedula": secret})
    assert response.status_code == 422
    assert secret not in response.text
    assert "input" not in response.text


def test_other_endpoints_keep_the_standard_422_body(client, make_user, auth_headers):
    response = client.post(
        "/api/v1/bags", json={"tag_code": "x"}, headers=auth_headers(make_user())
    )
    assert response.status_code == 422
    assert "input" in response.text


# CA-13 ---------------------------------------------------------------------


def test_ca13_ticket_code_is_locked_after_five_failures(client, limiter, ticket):
    for _ in range(5):
        assert _lookup(client, "K7ANA2", "9-999-9999").status_code == 404
    locked = _lookup(client, "K7ANA2")  # correct data, still refused
    assert locked.status_code == 429
    assert locked.headers["Retry-After"] == "900"
    assert "Demasiados intentos" in locked.json()["detail"]


def test_ca13_lock_expires_and_success_resets_the_ticket_counter(
    client, limiter, clock, ticket
):
    for _ in range(5):
        _lookup(client, "K7ANA2", "9-999-9999")
    clock.advance(901)
    assert _lookup(client, "K7ANA2").status_code == 200
    for _ in range(4):  # the success cleared the counter: four more do not lock
        _lookup(client, "K7ANA2", "9-999-9999")
    assert _lookup(client, "K7ANA2").status_code == 200


def test_ca13_ip_is_locked_after_ten_failures_on_different_codes(client, limiter):
    for index in range(10):
        _lookup(client, f"{'ABCDEFGHJK'[index]}2BCDE")
    response = _lookup(client, "QQQQQQ")
    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0


def test_ca13_unknown_codes_count_like_existing_ones(client, limiter):
    for _ in range(5):
        _lookup(client, "ZZZZZZ")
    assert _lookup(client, "ZZZZZZ").status_code == 429


def test_ca13_retry_after_counts_down(client, limiter, clock, ticket):
    for _ in range(5):
        _lookup(client, "K7ANA2", "9-999-9999")
    clock.advance(600)
    assert _lookup(client, "K7ANA2").headers["Retry-After"] == "300"


# Constant-time path and logging ---------------------------------------------


def test_lookup_always_computes_the_hash(client, ticket, monkeypatch):
    from app.services import tracking_service

    calls: list[str] = []
    real = tracking_service.hash_cedula

    def spy(raw: str) -> str:
        calls.append(raw)
        return real(raw)

    monkeypatch.setattr(tracking_service, "hash_cedula", spy)
    _lookup(client, "ZZZZZZ")
    _lookup(client, "K7ANA2", "9-999-9999")
    _lookup(client, "K7ANA2")
    assert len(calls) == 3


def test_lookup_logs_mask_the_code_and_never_contain_the_cedula(client, ticket, caplog):
    from app.core.tickets import hash_cedula

    caplog.set_level(logging.DEBUG)
    _lookup(client, "K7ANA2", "9-999-9999")
    _lookup(client, "K7ANA2")
    for _ in range(5):
        _lookup(client, "K7ANA2", "9-999-9999")
    _lookup(client, "K7ANA2")  # refused while locked
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert "K7****" in logged
    for forbidden in ("K7ANA2", "9-999-9999", "9999999", CEDULA, hash_cedula(CEDULA)):
        assert forbidden not in logged


# CA-14: token isolation -------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    ["ticket", "bags", "bags/1", "claims", "claims/1"],
)
def test_ca14_staff_token_gets_401_on_tracking_routes(
    client, make_user, auth_headers, path
):
    for role in ("agent", "supervisor"):
        response = client.get(
            f"/api/v1/tracking/{path}", headers=auth_headers(make_user(role))
        )
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"


def test_ca14_staff_token_cannot_create_tracking_claims(
    client, make_user, auth_headers
):
    response = client.post(
        "/api/v1/tracking/claims",
        json={"bag_id": 1, "type": "retrasada", "description": "x"},
        headers=auth_headers(make_user()),
    )
    assert response.status_code == 401


def test_ca14_ticket_token_gets_401_on_staff_routes(client, ticket, ticket_headers):
    headers = ticket_headers(ticket)
    for path in ("/bags", "/claims", "/notifications", "/dashboard", "/tickets/K7ANA2"):
        assert client.get(f"/api/v1{path}", headers=headers).status_code == 401, path


@pytest.mark.parametrize("path", ["ticket", "bags", "bags/1", "claims", "claims/1"])
def test_tracking_routes_require_a_token(client, path):
    response = client.get(f"/api/v1/tracking/{path}")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def _forge(claims: dict, secret: str | None = None) -> dict[str, str]:
    settings = get_settings()
    token = jwt.encode(
        claims, secret or settings.jwt_secret, algorithm=settings.jwt_algorithm
    )
    return {"Authorization": f"Bearer {token}"}


def test_tracking_rejects_expired_untyped_and_badly_signed_tokens(client, ticket):
    now = int(datetime.now(UTC).timestamp())
    valid = {"sub": str(ticket.id), "typ": "ticket", "iat": now, "exp": now + 600}
    assert (
        client.get("/api/v1/tracking/ticket", headers=_forge(valid)).status_code == 200
    )
    cases = [
        {**valid, "exp": now - 5},
        {k: v for k, v in valid.items() if k != "typ"},
        {**valid, "typ": "staff"},
        {**valid, "sub": "abc"},
        {**valid, "sub": "999999"},
    ]
    for claims in cases:
        response = client.get("/api/v1/tracking/ticket", headers=_forge(claims))
        assert response.status_code == 401, claims
    bad = _forge(valid, secret="another-secret-that-is-long-enough-1234567")
    assert client.get("/api/v1/tracking/ticket", headers=bad).status_code == 401
    garbage = {"Authorization": "Bearer not-a-jwt"}
    assert client.get("/api/v1/tracking/ticket", headers=garbage).status_code == 401


def test_ticket_token_from_lookup_works_end_to_end(client, ticket):
    token = _lookup(client, "K7ANA2").json()["access_token"]
    response = client.get(
        "/api/v1/tracking/ticket", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["ticket_code"] == "K7ANA2"
    assert set(response.json()) == {
        "ticket_code",
        "passenger_name",
        "flight",
        "email_notifications",
    }


# CA-04 / CA-17: bags ------------------------------------------------------------


def test_ca04_ticket_cannot_see_the_bag_of_another_ticket(
    client, ticket, make_ticket, make_bag, ticket_headers
):
    other_bag = make_bag(make_ticket())
    response = client.get(
        f"/api/v1/tracking/bags/{other_bag.id}", headers=ticket_headers(ticket)
    )
    missing = client.get("/api/v1/tracking/bags/999999", headers=ticket_headers(ticket))
    assert response.status_code == missing.status_code == 404
    assert response.json() == missing.json() | {}


def test_ca04_list_only_contains_the_bags_of_the_ticket(
    client, ticket, make_ticket, make_bag, ticket_headers
):
    mine = make_bag(ticket)
    make_bag(make_ticket())
    response = client.get("/api/v1/tracking/bags", headers=ticket_headers(ticket))
    assert [b["id"] for b in response.json()] == [mine.id]


def test_ca17_bag_detail_shows_the_route_in_ascending_order(
    client, db, ticket, make_bag, ticket_headers
):
    bag = make_bag(ticket, status="retrasado")
    _add_event(db, bag, "llegado", "MIA - Banda 4", 3)
    _add_event(db, bag, "registrado", "PTY - Check-in", 1)
    _add_event(db, bag, "en_transito", "PTY - Pista", 2)

    response = client.get(
        f"/api/v1/tracking/bags/{bag.id}", headers=ticket_headers(ticket)
    )

    assert response.status_code == 200
    body = response.json()
    assert [e["status"] for e in body["events"]] == [
        "registrado",
        "en_transito",
        "llegado",
    ]
    assert body["events"][0]["location"] == "PTY - Check-in"
    assert body["current_location"] == "MIA - Banda 4"
    assert body["flight"]["number"] == ticket.flight.number
    for event in body["events"]:
        assert set(event) == {"status", "location", "note", "created_at"}
    assert "created_by" not in response.text


def test_bag_detail_includes_the_open_claim_id(
    client, ticket, make_claim, ticket_headers
):
    claim = make_claim(ticket)
    response = client.get(
        f"/api/v1/tracking/bags/{claim.bag_id}", headers=ticket_headers(ticket)
    )
    assert response.json()["open_claim_id"] == claim.id


# Claims -------------------------------------------------------------------------


def _payload(bag_id: int, type_: str = "retrasada") -> dict:
    return {"bag_id": bag_id, "type": type_, "description": "La maleta no llego."}


def test_ca01_create_claim_returns_201_and_notifies_the_ticket_once(
    client, db, ticket, make_bag, ticket_headers, make_user, auth_headers, outbox
):
    bag = make_bag(ticket, status="retrasado")

    response = client.post(
        "/api/v1/tracking/claims", json=_payload(bag.id), headers=ticket_headers(ticket)
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "abierto"
    assert body["bag_tag_code"] == bag.tag_code
    assert "is_overdue" not in body
    assert db.query(Claim).filter(Claim.ticket_id == ticket.id).count() == 1
    assert (
        db.query(Notification).filter(Notification.ticket_id == ticket.id).count() == 1
    )
    assert len(outbox) == 1 and outbox[0]["to"] == "ana@example.com"
    inbox = client.get(
        "/api/v1/notifications?ticket_code=K7ANA2",
        headers=auth_headers(make_user("supervisor")),
    )
    assert len(inbox.json()) == 1


def test_ca02_claim_on_registered_bag_is_422(client, ticket, make_bag, ticket_headers):
    bag = make_bag(ticket, status="registrado")
    response = client.post(
        "/api/v1/tracking/claims", json=_payload(bag.id), headers=ticket_headers(ticket)
    )
    assert response.status_code == 422


def test_ca10_second_open_claim_returns_409(client, ticket, make_bag, ticket_headers):
    bag = make_bag(ticket, status="retrasado")
    headers = ticket_headers(ticket)
    first = client.post(
        "/api/v1/tracking/claims", json=_payload(bag.id), headers=headers
    )
    second = client.post(
        "/api/v1/tracking/claims", json=_payload(bag.id), headers=headers
    )
    assert (first.status_code, second.status_code) == (201, 409)


def test_claim_on_a_bag_of_another_ticket_is_404(
    client, ticket, make_ticket, make_bag, ticket_headers
):
    other = make_bag(make_ticket(), status="retrasado")
    response = client.post(
        "/api/v1/tracking/claims",
        json=_payload(other.id),
        headers=ticket_headers(ticket),
    )
    assert response.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"bag_id": 1, "type": "otro", "description": "x"},
        {"bag_id": 1, "type": "retrasada", "description": ""},
        {"type": "retrasada", "description": "x"},
    ],
)
def test_create_claim_validates_the_payload(client, ticket, ticket_headers, payload):
    response = client.post(
        "/api/v1/tracking/claims", json=payload, headers=ticket_headers(ticket)
    )
    assert response.status_code == 422


def test_ca15_claims_are_scoped_to_the_ticket_and_newest_first(
    client, ticket, make_ticket, make_claim, ticket_headers
):
    old = make_claim(ticket, age_hours=5)
    new = make_claim(ticket, age_hours=1)
    foreign = make_claim(make_ticket())
    headers = ticket_headers(ticket)

    listing = client.get("/api/v1/tracking/claims", headers=headers)
    assert [c["id"] for c in listing.json()] == [new.id, old.id]
    assert (
        client.get(f"/api/v1/tracking/claims/{new.id}", headers=headers).status_code
        == 200
    )
    denied = client.get(f"/api/v1/tracking/claims/{foreign.id}", headers=headers)
    missing = client.get("/api/v1/tracking/claims/999999", headers=headers)
    assert denied.status_code == missing.status_code == 404
    assert denied.json() == missing.json()


def test_claim_detail_has_the_documented_fields(
    client, ticket, make_claim, ticket_headers
):
    claim = make_claim(ticket)
    body = client.get(
        f"/api/v1/tracking/claims/{claim.id}", headers=ticket_headers(ticket)
    ).json()
    assert set(body) == {
        "id",
        "bag_id",
        "bag_tag_code",
        "type",
        "description",
        "status",
        "resolution_note",
        "created_at",
        "resolved_at",
    }
