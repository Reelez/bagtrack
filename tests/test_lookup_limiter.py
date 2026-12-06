"""BR-12: failed-attempt limiter of the public lookup (unit tests, injected clock)."""

import threading

import pytest

from app.services.lookup_limiter import (
    LookupBlocked,
    LookupLimiter,
    client_key,
    get_lookup_limiter,
)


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


def test_nothing_is_locked_without_failures(clock) -> None:
    assert _limiter(clock).retry_after("1.1.1.1", "AAAAAA") is None


def test_ticket_code_locks_at_the_fifth_failure(clock) -> None:
    limiter = _limiter(clock)
    for _ in range(4):
        limiter.acquire("1.1.1.1", "AAAAAA")
    assert limiter.retry_after("1.1.1.1", "AAAAAA") is None
    limiter.acquire("1.1.1.1", "AAAAAA")
    assert limiter.retry_after("1.1.1.1", "AAAAAA") == 900
    # The lock is on the ticket code: another IP is refused too, another code is not.
    assert limiter.retry_after("2.2.2.2", "AAAAAA") == 900
    assert limiter.retry_after("2.2.2.2", "BBBBBB") is None


def test_ip_locks_at_the_tenth_failure_across_different_codes(clock) -> None:
    limiter = _limiter(clock)
    for index in range(9):
        limiter.acquire("1.1.1.1", f"CODE{index:02d}")
    assert limiter.retry_after("1.1.1.1", "ZZZZZZ") is None
    limiter.acquire("1.1.1.1", "CODE09")
    assert limiter.retry_after("1.1.1.1", "ZZZZZZ") == 900
    assert limiter.retry_after("9.9.9.9", "ZZZZZZ") is None


def test_retry_after_counts_down_and_the_lock_expires(clock) -> None:
    limiter = _limiter(clock)
    for _ in range(5):
        limiter.acquire("1.1.1.1", "AAAAAA")
    clock.advance(600)
    assert limiter.retry_after("1.1.1.1", "AAAAAA") == 300
    clock.advance(299.5)
    assert limiter.retry_after("1.1.1.1", "AAAAAA") == 1  # rounded up
    clock.advance(0.5)
    assert limiter.retry_after("1.1.1.1", "AAAAAA") is None


def test_counters_restart_after_an_expired_lock(clock) -> None:
    limiter = _limiter(clock, window_seconds=3600, lockout_seconds=60)
    for _ in range(5):
        limiter.acquire("1.1.1.1", "AAAAAA")
    clock.advance(61)
    assert limiter.retry_after("1.1.1.1", "AAAAAA") is None
    for _ in range(4):  # a fresh count: four failures do not lock again
        limiter.acquire("1.1.1.1", "AAAAAA")
    assert limiter.retry_after("1.1.1.1", "AAAAAA") is None


def test_failures_outside_the_window_do_not_add_up(clock) -> None:
    limiter = _limiter(clock)
    for _ in range(4):
        limiter.acquire("1.1.1.1", "AAAAAA")
    clock.advance(901)
    limiter.acquire("1.1.1.1", "AAAAAA")  # starts a new window
    assert limiter.retry_after("1.1.1.1", "AAAAAA") is None


def test_success_resets_only_the_ticket_counter(clock) -> None:
    limiter = _limiter(clock)
    for _ in range(4):
        limiter.acquire("1.1.1.1", "AAAAAA")
    limiter.release_success(limiter.acquire("1.1.1.1", "AAAAAA"))
    for _ in range(4):  # ticket counter restarted: still below five
        limiter.acquire("1.1.1.1", "AAAAAA")
    assert limiter.retry_after("1.1.1.1", "AAAAAA") is None
    # The IP counter keeps the 8 failures (the success was refunded): two more lock it.
    limiter.acquire("1.1.1.1", "BBBBBB")
    limiter.acquire("1.1.1.1", "CCCCCC")
    assert limiter.retry_after("1.1.1.1", "DDDDDD") == 900


def test_a_success_refunds_its_slot_and_leaves_no_trace(clock) -> None:
    limiter = _limiter(clock)
    limiter.release_success(limiter.acquire("1.1.1.1", "AAAAAA"))
    assert limiter.size() == 0


def test_a_success_on_the_last_slot_does_not_lock(clock) -> None:
    limiter = _limiter(clock, max_failures_per_ip=3, max_failures_per_ticket=3)
    for _ in range(2):
        limiter.acquire("1.1.1.1", "AAAAAA")
    reservation = limiter.acquire("1.1.1.1", "AAAAAA")  # the reservation locks...
    assert limiter.retry_after("1.1.1.1", "BBBBBB") == 900
    limiter.release_success(reservation)  # ...and the refund lifts the IP lock
    assert limiter.retry_after("1.1.1.1", "BBBBBB") is None


def test_a_refund_from_an_older_window_is_ignored(clock) -> None:
    limiter = _limiter(clock)
    reservation = limiter.acquire("1.1.1.1", "AAAAAA")
    clock.advance(901)
    limiter.acquire("1.1.1.1", "BBBBBB")  # new window for the IP
    limiter.release_success(reservation)
    assert limiter._entries[("ip", "1.1.1.1")].failures == 1  # noqa: SLF001


def test_acquire_raises_with_the_remaining_seconds_while_locked(clock) -> None:
    limiter = _limiter(clock)
    for _ in range(5):
        limiter.acquire("1.1.1.1", "AAAAAA")
    clock.advance(100)
    with pytest.raises(LookupBlocked) as blocked:
        limiter.acquire("2.2.2.2", "AAAAAA")
    assert blocked.value.retry_after == 800
    assert limiter.size() == 2  # the refused attempt created nothing


def test_concurrent_acquires_never_exceed_the_limit(clock) -> None:
    limiter = _limiter(clock, max_failures_per_ip=1_000)
    barrier = threading.Barrier(40)
    granted: list[int] = []

    def attempt(number: int) -> None:
        barrier.wait()
        try:
            limiter.acquire(f"10.0.0.{number}", "AAAAAA")
        except LookupBlocked:
            return
        granted.append(number)

    threads = [threading.Thread(target=attempt, args=(n,)) for n in range(40)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(granted) == 5


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("203.0.113.7", "203.0.113.7"),
        ("2001:db8:1:2:aaaa:bbbb:cccc:dddd", "2001:db8:1:2::/64"),
        ("2001:db8:1:2::1", "2001:db8:1:2::/64"),
        ("2001:0DB8:0001:0002::ffff", "2001:db8:1:2::/64"),
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("fe80::1%eth0", "fe80::/64"),
        ("testclient", "testclient"),
    ],
)
def test_client_key_groups_ipv6_by_64_prefix(host: str, expected: str) -> None:
    assert client_key(host) == expected


def test_memory_is_bounded_by_the_key_cap(clock) -> None:
    limiter = _limiter(clock, max_keys=50)
    for index in range(500):
        clock.advance(0.001)
        limiter.acquire(f"10.0.{index // 250}.{index % 250}", f"T{index:05d}")
    assert limiter.size() <= 50


def test_expired_entries_are_pruned_before_live_ones_are_evicted(clock) -> None:
    limiter = _limiter(clock, max_keys=4, window_seconds=10)
    limiter.acquire("1.1.1.1", "AAAAAA")  # two keys: ip and ticket
    limiter.acquire("2.2.2.2", "BBBBBB")  # four keys
    clock.advance(11)  # all four are now stale
    limiter.acquire("3.3.3.3", "CCCCCC")
    assert limiter.size() == 2


def test_live_locks_survive_the_cap_when_older_unlocked_entries_exist(clock) -> None:
    limiter = _limiter(clock, max_keys=6)
    for _ in range(5):
        limiter.acquire("1.1.1.1", "AAAAAA")  # locked: 2 keys
    for index in range(10):
        clock.advance(1)
        limiter.acquire(f"9.9.9.{index}", f"X{index:05d}")
    assert limiter.size() <= 6


def test_concurrent_failures_are_counted_exactly(clock) -> None:
    limiter = _limiter(
        clock, max_failures_per_ticket=10_000, max_failures_per_ip=10_000
    )

    def hammer() -> None:
        for _ in range(200):
            limiter.acquire("1.1.1.1", "AAAAAA")

    threads = [threading.Thread(target=hammer) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert limiter._entries[("ticket", "AAAAAA")].failures == 1600  # noqa: SLF001


def test_get_lookup_limiter_reads_the_settings_and_is_cached() -> None:
    first = get_lookup_limiter()
    assert first is get_lookup_limiter()
    assert first._max_ip == 10  # noqa: SLF001
    assert first._max_ticket == 5  # noqa: SLF001
    assert first._window == 900  # noqa: SLF001
    assert first._lockout == 900  # noqa: SLF001


@pytest.mark.parametrize(
    "name",
    [
        "ticket_token_expire_minutes",
        "lookup_max_failures_per_ip",
        "lookup_max_failures_per_ticket",
        "lookup_window_seconds",
        "lookup_lockout_seconds",
    ],
)
def test_lookup_settings_must_be_positive(monkeypatch, name: str) -> None:
    from pydantic import ValidationError

    from app.core.config import Settings

    monkeypatch.setenv(name.upper(), "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
