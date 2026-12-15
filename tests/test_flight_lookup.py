"""Public lookup by flight number, passport and date (ADR-0010, issue #99)."""

import logging
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient
from jose import jwt

from app.core.exceptions import NotFoundError, RateLimitedError
from app.core.tickets import flight_date_window, normalize_flight_number
from app.schemas.tracking import FlightLookupRequest
from app.services import tracking_service
from app.services.lookup_limiter import LookupLimiter

PASSPORT = "PA1234567"
OTHER_PASSPORT = "PB7654321"
LOOKUP_BY_FLIGHT = "/api/v1/tracking/lookup-by-flight"
LOOKUP = "/api/v1/tracking/lookup"
NOT_FOUND_BODY = {
    "detail": (
        "No encontramos una compra con ese ID de compra y ese número de pasaporte."
    )
}
# 10:00 in Panama (UTC-5) on 2026-12-14.
DEPARTURE = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)


def _body(
    number: str = "CM101", cedula: str = PASSPORT, day: str = "2026-12-14"
) -> dict[str, str]:
    return {"flight_number": number, "cedula": cedula, "flight_date": day}


def _post(client: TestClient, **kwargs):
    return client.post(LOOKUP_BY_FLIGHT, json=_body(**kwargs))


@pytest.fixture
def passenger(make_flight, make_ticket, make_bag):
    flight = make_flight("CM101", departure_at=DEPARTURE)
    ticket = make_ticket(ticket_code="K7ANA2", flight=flight, cedula=PASSPORT)
    make_bag(ticket, status="retrasado")
    make_bag(ticket, status="registrado")
    return ticket


# CA-18 ---------------------------------------------------------------------


def test_ca18_lookup_by_flight_returns_token_summary_and_bags(client, passenger):
    response = _post(client)

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 1800
    claims = jwt.get_unverified_claims(body["access_token"])
    assert claims["typ"] == "ticket" and claims["sub"] == str(passenger.id)
    assert body["ticket"]["flight"]["number"] == "CM101"
    assert len(body["bags"]) == 2
    assert {bag["status"] for bag in body["bags"]} == {"retrasado", "registrado"}


def test_ca18_the_issued_token_works_on_the_tracking_endpoints(client, passenger):
    token = _post(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    bags = client.get("/api/v1/tracking/bags", headers=headers)
    ticket = client.get("/api/v1/tracking/ticket", headers=headers)
    bag_id = bags.json()[0]["id"]
    claim = client.post(
        "/api/v1/tracking/claims",
        headers=headers,
        json={"bag_id": bag_id, "type": "retrasada", "description": "It never came"},
    )

    assert bags.status_code == 200 and len(bags.json()) == 2
    assert ticket.json()["ticket_code"] == "K7ANA2"
    assert claim.status_code == 201 and claim.json()["bag_id"] == bag_id


@pytest.mark.parametrize(
    "number", ["CM101", "cm101", "cm 101", " Cm-101 ", "ＣＭ１０１"]
)
def test_ca18_flight_number_and_passport_are_normalized(client, passenger, number):
    response = _post(client, number=number, cedula="pa-123 4567")

    assert response.status_code == 200
    assert response.json()["ticket"]["ticket_code"] == "K7ANA2"


def test_ca18_departure_date_is_a_calendar_day_in_panama_time(
    client, make_flight, make_ticket
):
    # 23:59 on the 14th in Panama is already the 15th in UTC; 00:00 on the 15th in
    # Panama is 05:00 UTC.
    late = make_flight("CM201", departure_at=datetime(2026, 12, 15, 4, 59, tzinfo=UTC))
    early = make_flight("CM202", departure_at=datetime(2026, 12, 15, 5, 0, tzinfo=UTC))
    make_ticket(ticket_code="LATE22", flight=late, cedula=PASSPORT)
    make_ticket(ticket_code="EARLY2", flight=early, cedula=PASSPORT)

    assert _post(client, number="CM201", day="2026-12-14").status_code == 200
    assert _post(client, number="CM201", day="2026-12-15").status_code == 404
    assert _post(client, number="CM202", day="2026-12-14").status_code == 404
    assert _post(client, number="CM202", day="2026-12-15").status_code == 200


def test_ca18_the_same_flight_number_on_another_day_is_another_flight(
    client, make_flight, make_ticket
):
    monday = make_flight("CM300", departure_at=datetime(2026, 12, 14, 15, tzinfo=UTC))
    tuesday = make_flight("CM300", departure_at=datetime(2026, 12, 15, 15, tzinfo=UTC))
    make_ticket(ticket_code="MON222", flight=monday, cedula=PASSPORT)
    make_ticket(ticket_code="TUE222", flight=tuesday, cedula=PASSPORT)

    first = _post(client, number="CM300", day="2026-12-14").json()
    second = _post(client, number="CM300", day="2026-12-15").json()

    assert first["ticket"]["ticket_code"] == "MON222"
    assert second["ticket"]["ticket_code"] == "TUE222"


def test_ca18_with_several_matches_the_lowest_ticket_id_wins(
    client, make_flight, make_ticket
):
    flight = make_flight("CM400", departure_at=DEPARTURE)
    first = make_ticket(ticket_code="FIRST2", flight=flight, cedula=PASSPORT)
    make_ticket(ticket_code="SECND2", flight=flight, cedula=PASSPORT)

    response = _post(client, number="CM400")

    assert response.json()["ticket"]["ticket_code"] == "FIRST2"
    assert jwt.get_unverified_claims(response.json()["access_token"])["sub"] == str(
        first.id
    )


def test_ca18_another_passenger_of_the_same_flight_is_not_confused(
    client, make_flight, make_ticket
):
    flight = make_flight("CM500", departure_at=DEPARTURE)
    make_ticket(ticket_code="ANA222", flight=flight, cedula=PASSPORT)
    make_ticket(ticket_code="LUIS22", flight=flight, cedula=OTHER_PASSPORT)

    response = _post(client, number="CM500", cedula=OTHER_PASSPORT)

    assert response.json()["ticket"]["ticket_code"] == "LUIS22"


def test_lookup_by_purchase_id_keeps_working(client, passenger):
    response = client.post(LOOKUP, json={"ticket_code": "K7ANA2", "cedula": PASSPORT})

    assert response.status_code == 200


# CA-19 ---------------------------------------------------------------------


def test_ca19_wrong_passport_unknown_flight_and_wrong_date_give_identical_404(
    client, passenger
):
    wrong_passport = _post(client, cedula="PX0000000")
    unknown_flight = _post(client, number="XX999")
    wrong_date = _post(client, day="2026-12-13")
    old_lookup = client.post(
        LOOKUP, json={"ticket_code": "K7ANA2", "cedula": "PX0000000"}
    )

    for response in (wrong_passport, unknown_flight, wrong_date):
        assert response.status_code == 404
        assert response.json() == NOT_FOUND_BODY
        assert response.content == old_lookup.content


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"day": "2026-13-45"}, "flight_date"),
        ({"day": "14/12/2026"}, "flight_date"),
        ({"day": "2026-12-14T10:00:00"}, "flight_date"),
        ({"day": ""}, "flight_date"),
        ({"day": "9999-12-31"}, "flight_date"),
        ({"day": "0001-01-01"}, "flight_date"),
        ({"day": "1999-12-31"}, "flight_date"),
        ({"day": "2101-01-01"}, "flight_date"),
        ({"number": "C"}, "flight_number"),
        ({"number": "CM12345"}, "flight_number"),
        ({"number": "CMABC"}, "flight_number"),
        ({"number": "CM"}, "flight_number"),
        ({"number": "C" * 25}, "flight_number"),
        ({"cedula": "AB1"}, "cedula"),
        ({"cedula": "A" * 21}, "cedula"),
    ],
)
def test_ca19_malformed_fields_return_422_naming_the_field(client, override, field):
    response = _post(client, **override)

    assert response.status_code == 422
    assert [error["loc"][-1] for error in response.json()["detail"]] == [field]


def test_ca19_422_does_not_echo_what_the_client_typed(client):
    response = _post(client, cedula="AB1", number="C", day="soon")

    assert response.status_code == 422
    for error in response.json()["detail"]:
        assert "input" not in error and "ctx" not in error
    for typed in ("AB1", "soon"):
        assert typed not in response.text


def test_ca19_missing_fields_return_422(client):
    response = client.post(LOOKUP_BY_FLIGHT, json={"flight_number": "CM101"})

    assert response.status_code == 422
    fields = {error["loc"][-1] for error in response.json()["detail"]}
    assert fields == {"cedula", "flight_date"}


def test_ca19_ip_is_locked_after_ten_failures_on_different_flights(client, passenger):
    for index in range(10):
        assert _post(client, number=f"ZZ{index + 100}").status_code == 404

    blocked = _post(client)

    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    assert "Demasiados intentos" in blocked.json()["detail"]


def test_ca19_flight_is_locked_after_five_failures_even_with_correct_data(
    client, passenger
):
    for _ in range(5):
        assert _post(client, cedula="PX0000000").status_code == 404

    blocked = _post(client)

    assert blocked.status_code == 429
    assert 0 < int(blocked.headers["Retry-After"]) <= 900
    # Another flight (same client, under its limit) is not affected.
    assert _post(client, number="CM999").status_code == 404


def test_ca19_a_ticket_lock_does_not_block_the_flight_lookup_and_vice_versa(
    client, passenger
):
    for _ in range(5):
        bad = client.post(LOOKUP, json={"ticket_code": "K7ANA2", "cedula": "PX00000"})
        assert bad.status_code == 404
    assert (
        client.post(LOOKUP, json={"ticket_code": "K7ANA2", "cedula": PASSPORT})
    ).status_code == 429

    assert _post(client).status_code == 200


def _limiter(**overrides) -> LookupLimiter:
    values = {
        "max_failures_per_ip": 100,
        "max_failures_per_ticket": 5,
        "max_failures_per_flight": 5,
        "window_seconds": 900,
        "lockout_seconds": 900,
    }
    values.update(overrides)
    return LookupLimiter(**values)


def _request(passport: str = "PX0000000", number: str = "CM101") -> FlightLookupRequest:
    return FlightLookupRequest(
        flight_number=number, cedula=passport, flight_date=date(2026, 12, 14)
    )


def test_ca19_the_flight_counter_is_shared_across_clients(db, passenger):
    limiter = _limiter()
    for index in range(5):
        with pytest.raises(NotFoundError):
            tracking_service.lookup_by_flight(
                db, limiter, f"10.0.0.{index}", _request()
            )

    with pytest.raises(RateLimitedError) as blocked:
        tracking_service.lookup_by_flight(db, limiter, "10.9.9.9", _request(PASSPORT))

    assert blocked.value.retry_after > 0


def test_ca19_a_success_never_clears_the_failures_of_the_flight(db, passenger):
    """Otherwise a passenger with valid data could reset a guessing attacker."""
    limiter = _limiter()
    for index in range(4):
        with pytest.raises(NotFoundError):
            tracking_service.lookup_by_flight(
                db, limiter, f"10.0.0.{index}", _request()
            )

    for index in range(3):
        result = tracking_service.lookup_by_flight(
            db, limiter, f"10.1.0.{index}", _request(PASSPORT)
        )
        assert result.ticket.ticket_code == "K7ANA2"

    # Four failures remain: the fifth locks the flight, a success only refunded
    # its own slot.
    with pytest.raises(NotFoundError):
        tracking_service.lookup_by_flight(db, limiter, "10.2.0.1", _request())
    with pytest.raises(RateLimitedError):
        tracking_service.lookup_by_flight(db, limiter, "10.2.0.2", _request(PASSPORT))


def test_ca19_a_success_refunds_the_client_slot(db, passenger):
    limiter = _limiter(max_failures_per_ip=2)
    for _ in range(10):
        tracking_service.lookup_by_flight(db, limiter, "10.0.0.1", _request(PASSPORT))

    assert limiter.size() == 0


def test_the_passport_hash_is_computed_and_compared_on_every_path(
    db, passenger, monkeypatch
):
    """Unknown flight, wrong passport and success all run the same hash and compare."""
    calls = {"hash": 0, "compare": 0}
    real_hash = tracking_service.hash_cedula
    real_compare = tracking_service.hmac.compare_digest

    def counting_hash(value: str) -> str:
        calls["hash"] += 1
        return real_hash(value)

    def counting_compare(left: str, right: str) -> bool:
        calls["compare"] += 1
        return real_compare(left, right)

    monkeypatch.setattr(tracking_service, "hash_cedula", counting_hash)
    monkeypatch.setattr(tracking_service.hmac, "compare_digest", counting_compare)
    limiter = _limiter()

    for number, passport in (
        ("ZZ999", PASSPORT),
        ("CM101", "PX0000000"),
        ("CM101", PASSPORT),
    ):
        calls.update(hash=0, compare=0)
        try:
            tracking_service.lookup_by_flight(
                db, limiter, "10.0.0.1", _request(passport, number)
            )
        except NotFoundError:
            pass
        assert calls == {"hash": 1, "compare": 1}


def test_ca19_neither_the_passport_nor_the_flight_input_is_logged_or_returned(
    client, passenger, caplog
):
    secret_passport = "ZQ9876543"
    caplog.set_level(logging.DEBUG)

    failed = _post(client, cedula=secret_passport, number="ZZ777", day="2031-02-03")
    refused = _post(client, cedula=secret_passport, number="ZZ777", day="2031-02-03")
    ok = _post(client)

    assert failed.status_code == 404
    assert ok.status_code == 200
    assert refused.status_code in (404, 429)
    logged = caplog.text
    for forbidden in (secret_passport, PASSPORT, "ZZ777", "2031-02-03", "CM101"):
        assert forbidden not in logged
    for response in (failed, ok):
        assert secret_passport not in response.text
        assert PASSPORT not in response.text
        assert "cedula_hash" not in response.text


def test_the_new_path_is_not_in_a_url_query_string(client, passenger):
    response = client.post(
        LOOKUP_BY_FLIGHT
        + "?flight_number=CM101&cedula=PA1234567&flight_date=2026-12-14"
    )

    assert response.status_code == 422


# Pure helpers ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("cm 101", "CM101"), ("CM-101", "CM101"), ("a1 2", "A12"), ("9W 1", "9W1")],
)
def test_normalize_flight_number(raw, expected):
    assert normalize_flight_number(raw) == expected


@pytest.mark.parametrize("raw", ["", "C1", "CM", "CM12345", "CMX1", "C M 1 0 1 0 1"])
def test_normalize_flight_number_rejects_malformed_values(raw):
    with pytest.raises(ValueError, match="flight number"):
        normalize_flight_number(raw)


def test_flight_date_window_is_a_panama_day_in_utc():
    start, end = flight_date_window(date(2026, 12, 14))

    assert start == datetime(2026, 12, 14, 5, 0, tzinfo=UTC)
    assert end == datetime(2026, 12, 15, 5, 0, tzinfo=UTC)
