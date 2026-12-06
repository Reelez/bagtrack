"""Review of #83 (issue #93): limiter atomicity, eviction, client keys, leaks.

The limiter tests go through `tracking_service.lookup` with the ticket repository
stubbed to "unknown ticket", so they exercise the real check-then-record flow
without a database.
"""

import logging
import smtplib
import threading
import time

import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import NotFoundError, RateLimitedError
from app.schemas.tracking import LookupRequest
from app.services import mailer, notification_service, tracking_service
from app.services.lookup_limiter import LookupLimiter

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
LOOKUP = "/api/v1/tracking/lookup"
LOGIN = "/api/v1/auth/login"
VICTIM = "VKTMZ2"


def _limiter(clock, **overrides) -> LookupLimiter:
    values = {
        "max_failures_per_ip": 10,
        "max_failures_per_ticket": 5,
        "window_seconds": 900,
        "lockout_seconds": 900,
        "clock": clock,
    }
    values.update(overrides)
    return LookupLimiter(**values)


def _code(index: int) -> str:
    """Distinct valid ticket codes for any index below 32**6."""
    return "".join(ALPHABET[(index // 32**p) % 32] for p in range(6))


def _request(code: str, cedula: str = "8-123-4567") -> LookupRequest:
    return LookupRequest(ticket_code=code, cedula=cedula)


@pytest.fixture
def unknown_tickets(monkeypatch: pytest.MonkeyPatch):
    """Every ticket lookup misses; `delay` simulates database latency."""
    state = {"delay": 0.0, "verified": 0}
    guard = threading.Lock()

    def _get_by_code(_db, _code):
        with guard:
            state["verified"] += 1
        time.sleep(state["delay"])

    monkeypatch.setattr(tracking_service.ticket_repository, "get_by_code", _get_by_code)
    return state


def _attempt(limiter: LookupLimiter, ip: str, code: str) -> str:
    try:
        tracking_service.lookup(None, limiter, ip, _request(code))  # type: ignore[arg-type]
    except RateLimitedError:
        return "limited"
    except NotFoundError:
        return "not_found"
    return "ok"


# 1. Atomic check-and-record ------------------------------------------------------


def test_a_burst_cannot_exceed_the_ticket_limit(clock, unknown_tickets) -> None:
    limiter = _limiter(clock, max_failures_per_ip=1_000)
    unknown_tickets["delay"] = 0.05
    threads_count = 40
    barrier = threading.Barrier(threads_count)
    outcomes: list[str] = []

    def worker(number: int) -> None:
        barrier.wait()
        outcomes.append(_attempt(limiter, f"10.0.0.{number}", "ZZZZZZ"))

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(threads_count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert unknown_tickets["verified"] <= 5
    assert outcomes.count("not_found") <= 5
    assert outcomes.count("limited") >= threads_count - 5


def test_a_burst_cannot_exceed_the_ip_limit(clock, unknown_tickets) -> None:
    limiter = _limiter(clock, max_failures_per_ticket=1_000)
    unknown_tickets["delay"] = 0.05
    threads_count = 40
    barrier = threading.Barrier(threads_count)

    def worker(number: int) -> None:
        barrier.wait()
        _attempt(limiter, "10.0.0.1", _code(number))

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(threads_count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert unknown_tickets["verified"] <= 10


# 2. Eviction never drops a live lock ---------------------------------------------


def _flood_ip(index: int) -> str:
    return f"10.{index // 65_536}.{index // 256 % 256}.{index % 256}"


def test_a_lock_survives_a_flood_of_other_failing_keys(clock, unknown_tickets) -> None:
    limiter = _limiter(clock)
    for _ in range(5):
        _attempt(limiter, "9.9.9.9", VICTIM)
    assert _attempt(limiter, "8.8.8.8", VICTIM) == "limited"

    for index in range(10_001):
        _attempt(limiter, _flood_ip(index), _code(index + 1))

    assert _attempt(limiter, "7.7.7.7", VICTIM) == "limited"


def test_when_every_entry_is_locked_new_keys_fail_closed(
    clock, unknown_tickets
) -> None:
    limiter = _limiter(
        clock, max_failures_per_ip=1, max_failures_per_ticket=1, max_keys=4
    )
    assert _attempt(limiter, "1.1.1.1", "AAAAAA") == "not_found"  # locks 2 keys
    assert _attempt(limiter, "2.2.2.2", "BBBBBB") == "not_found"  # locks 2 more
    assert limiter.size() == 4

    assert _attempt(limiter, "3.3.3.3", "CCCCCC") == "limited"
    assert _attempt(limiter, "4.4.4.4", "DDDDDD") == "limited"  # cached refusal
    assert limiter.size() == 4
    assert _attempt(limiter, "1.1.1.1", "ZZZZZZ") == "limited"  # existing locks held
    assert _attempt(limiter, "9.9.9.9", "AAAAAA") == "limited"

    clock.advance(901)  # the locks expire: new keys are accepted again
    assert _attempt(limiter, "3.3.3.3", "CCCCCC") == "not_found"


# 3 and 4. Client keys -----------------------------------------------------------


def _client_from(client: TestClient, host: str) -> TestClient:
    return TestClient(client.app, client=(host, 40_000))


def _post(client: TestClient, code: str):
    return client.post(LOOKUP, json={"ticket_code": code, "cedula": "8-123-4567"})


def test_ipv6_clients_share_the_counter_of_their_64_prefix(client, limiter) -> None:
    for index in range(10):
        response = _post(
            _client_from(client, f"2001:db8:1:2::{index + 1:x}"), _code(index)
        )
        assert response.status_code == 404
    same_prefix = _post(_client_from(client, "2001:db8:1:2:aaaa::9"), _code(50))
    assert same_prefix.status_code == 429
    other_prefix = _post(_client_from(client, "2001:db8:1:3::1"), _code(51))
    assert other_prefix.status_code == 404


def test_ipv4_mapped_ipv6_shares_the_counter_of_the_ipv4(client, limiter) -> None:
    for index in range(10):
        _post(_client_from(client, "::ffff:203.0.113.7"), _code(index))
    assert _post(_client_from(client, "203.0.113.7"), _code(60)).status_code == 429
    assert _post(_client_from(client, "203.0.113.8"), _code(61)).status_code == 404


def test_a_request_without_client_address_is_rejected(client, limiter) -> None:
    response = _post(TestClient(client.app, client=None), _code(1))  # type: ignore[arg-type]
    assert response.status_code == 400
    assert limiter.size() == 0


# 5. Delivery failures never log the recipient ------------------------------------


def test_smtp_failure_logs_never_contain_the_recipient_address(
    db, make_ticket, make_bag, monkeypatch, caplog
) -> None:
    from app.models import Notification

    address = "ana.private@example.com"

    def _refuse(to_address: str, _subject: str, _body: str) -> None:
        raise smtplib.SMTPRecipientsRefused({to_address: (550, b"no such user")})

    monkeypatch.setattr(mailer, "send_email", _refuse)
    ticket = make_ticket(email=address)
    bag = make_bag(ticket)
    notification = Notification(
        ticket_id=ticket.id, subject="s", body="b", related_bag_id=bag.id
    )
    db.add(notification)
    db.commit()

    with caplog.at_level(logging.DEBUG):
        assert notification_service.deliver(db, notification) is False

    assert "Failed to send notification" in caplog.text
    assert address not in caplog.text
    assert "ana.private" not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)


# 7. The staff login 422 never echoes the password ---------------------------------


def test_login_422_body_never_echoes_the_password(client) -> None:
    secret = "P" * 80
    response = client.post(LOGIN, json={"email": "a@example.com", "password": secret})
    assert response.status_code == 422
    assert secret not in response.text
    assert "input" not in response.text
    assert "ctx" not in response.text
