"""Failed-attempt limiter of the public ticket lookup (BR-12, ADR-0009).

Counts failed lookups per client and per normalized ticket code (whether or not the
ticket exists, so the limiter reveals nothing). When a counter reaches its limit
inside the window, that key is locked for `lockout_seconds`; while locked, even
correct data is refused. A success resets only the ticket-code counter.

The lookup by flight (ADR-0010) uses the same limiter with a second key namespace,
"flight" (flight number and date): both flows share the client counter, and each has
its own secondary counter. A flight key is shared by every passenger of the flight,
so a success only refunds its own slot and never resets the counter; otherwise a
passenger with valid data could clear the failures of someone guessing the others.

The check and the count are one atomic step: `acquire` refuses a locked key or
reserves a failure slot on both keys under the same lock, so a burst of concurrent
requests cannot exceed the limit while earlier ones are still being verified. The
caller verifies the ID document afterwards; on a match it calls `release_success`
(the slot is refunded and the ticket counter is reset), otherwise the reservation
simply stays as the recorded failure.

State lives in the memory of one process: it is lost on restart and not shared
between replicas (documented limit of ADR-0009). The clock is injectable so tests
can advance time. Memory is bounded: expired entries are pruned, and at the key cap
unlocked entries are evicted before anything else; live locks are never evicted, and
when every entry is locked new keys are refused (fail closed).
"""

import ipaddress
import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from app.core.config import get_settings

DEFAULT_MAX_KEYS = 10_000
IPV6_PREFIX_BITS = 64

_Key = tuple[str, str]

TICKET_NAMESPACE = "ticket"
FLIGHT_NAMESPACE = "flight"


def client_key(host: str) -> str:
    """Key under which a client address is counted.

    IPv4 is used as is, an IPv4-mapped IPv6 address counts as its IPv4, and any other
    IPv6 address counts as its /64 prefix: one host owns a whole /64, so keying by
    full address would let it rotate addresses around the per-client limit. Values
    that are not IP addresses are kept unchanged.
    """
    try:
        address = ipaddress.ip_address(host.partition("%")[0])
    except ValueError:
        return host
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is not None:
            return str(address.ipv4_mapped)
        return str(ipaddress.ip_network(f"{address}/{IPV6_PREFIX_BITS}", strict=False))
    return str(address)


class LookupBlocked(Exception):  # noqa: N818 (a refusal, not an error condition)
    """The lookup is refused: a key is locked or the limiter is saturated."""

    def __init__(self, retry_after: int) -> None:
        super().__init__(f"lookup blocked for {retry_after} seconds")
        self.retry_after = retry_after


@dataclass
class _Entry:
    window_start: float
    failures: int = 0
    locked_until: float = 0.0


@dataclass(frozen=True)
class Reservation:
    """A failure slot reserved by `acquire`, refundable with `release_success`."""

    ip_key: _Key
    ticket_key: _Key
    ip_window_start: float
    ticket_window_start: float = 0.0


class LookupLimiter:
    """Thread-safe fixed-window failure counter with temporary lockout."""

    def __init__(
        self,
        *,
        max_failures_per_ip: int,
        max_failures_per_ticket: int,
        max_failures_per_flight: int | None = None,
        window_seconds: float,
        lockout_seconds: float,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = DEFAULT_MAX_KEYS,
    ) -> None:
        self._max_ip = max_failures_per_ip
        self._max_ticket = max_failures_per_ticket
        self._max_flight = (
            max_failures_per_flight
            if max_failures_per_flight is not None
            else max_failures_per_ticket
        )
        self._window = window_seconds
        self._lockout = lockout_seconds
        self._clock = clock
        self._max_keys = max_keys
        self._entries: dict[_Key, _Entry] = {}
        self._lock = threading.Lock()
        # While every entry is locked, the earliest moment a lock expires: until
        # then a full table is known to have no room, so refusals are O(1).
        self._saturated_until = 0.0

    def acquire(
        self, client: str, ticket_code: str, *, namespace: str = TICKET_NAMESPACE
    ) -> Reservation:
        """Refuse a locked or saturated lookup, or reserve one failure slot.

        `ticket_code` is the secondary key (a ticket code, or a flight key when
        `namespace` is "flight"); each namespace has its own counter and limit.

        Raises `LookupBlocked` with the seconds to wait. Otherwise one failure is
        already counted against the client and the ticket code; the caller calls
        `release_success` if the ID document turns out to be correct.
        """
        now = self._clock()
        ip_key: _Key = ("ip", client)
        ticket_key: _Key = (namespace, ticket_code)
        with self._lock:
            remaining = max(
                self._remaining(ip_key, now), self._remaining(ticket_key, now)
            )
            if remaining > 0:
                raise LookupBlocked(math.ceil(remaining))
            for key in (ip_key, ticket_key):
                self._drop_if_stale(key, now)
            missing = sum(key not in self._entries for key in (ip_key, ticket_key))
            if not self._make_room(missing, now, keep=(ip_key, ticket_key)):
                raise LookupBlocked(self._saturated_retry_after(now))
            ip_window_start = self._count(ip_key, self._max_ip, now)
            ticket_window_start = self._count(
                ticket_key, self._limit_for(namespace), now
            )
        return Reservation(ip_key, ticket_key, ip_window_start, ticket_window_start)

    def release_success(self, reservation: Reservation) -> None:
        """A verified lookup: refund the client's slot and clear the ticket counter.

        A flight key is shared by many passengers, so it is only refunded.
        """
        with self._lock:
            self._refund(reservation.ip_key, reservation.ip_window_start, self._max_ip)
            if reservation.ticket_key[0] == FLIGHT_NAMESPACE:
                self._refund(
                    reservation.ticket_key,
                    reservation.ticket_window_start,
                    self._max_flight,
                )
            else:
                self._entries.pop(reservation.ticket_key, None)
            self._saturated_until = 0.0

    def _refund(self, key: _Key, window_start: float, limit: int) -> None:
        """Give back one failure slot reserved in the same window."""
        entry = self._entries.get(key)
        if entry is None or entry.window_start != window_start or entry.failures <= 0:
            return
        entry.failures -= 1
        if entry.failures < limit:
            entry.locked_until = 0.0  # the lock came from this reservation
        if entry.failures == 0:
            del self._entries[key]

    def retry_after(
        self, client: str, ticket_code: str, *, namespace: str = TICKET_NAMESPACE
    ) -> int | None:
        """Seconds until a lookup is allowed again, or None (read-only diagnostic)."""
        now = self._clock()
        with self._lock:
            remaining = max(
                self._remaining(("ip", client), now),
                self._remaining((namespace, ticket_code), now),
            )
        return math.ceil(remaining) if remaining > 0 else None

    def _limit_for(self, namespace: str) -> int:
        return self._max_flight if namespace == FLIGHT_NAMESPACE else self._max_ticket

    def size(self) -> int:
        """Number of tracked keys (for tests and diagnostics)."""
        with self._lock:
            return len(self._entries)

    def _remaining(self, key: _Key, now: float) -> float:
        entry = self._entries.get(key)
        return entry.locked_until - now if entry is not None else 0.0

    def _drop_if_stale(self, key: _Key, now: float) -> None:
        entry = self._entries.get(key)
        if entry is not None and self._is_stale(entry, now):
            del self._entries[key]

    def _count(self, key: _Key, limit: int, now: float) -> float:
        """Add one failure (the entry exists or room was made); return its window."""
        entry = self._entries.get(key)
        if entry is None:
            entry = self._entries[key] = _Entry(window_start=now)
        entry.failures += 1
        if entry.failures >= limit:
            entry.locked_until = now + self._lockout
        return entry.window_start

    def _is_stale(self, entry: _Entry, now: float) -> bool:
        """An expired lock, or an over window without lock, carries no information."""
        if entry.locked_until > now:
            return False
        expired_lock = entry.locked_until > 0
        return expired_lock or now - entry.window_start >= self._window

    def _make_room(self, missing: int, now: float, keep: tuple[_Key, ...]) -> bool:
        """Make room for `missing` new keys without ever evicting a live lock."""
        if missing == 0 or len(self._entries) + missing <= self._max_keys:
            return True
        if now < self._saturated_until:
            return False
        for key in [k for k, e in self._entries.items() if self._is_stale(e, now)]:
            del self._entries[key]
        shortfall = len(self._entries) + missing - self._max_keys
        if shortfall > 0:
            # Insertion order is window-start order: drop the oldest unlocked
            # entries, a small batch at a time so a full table is not rescanned on
            # every new key.
            batch = max(shortfall, self._max_keys // 100)
            victims = []
            for key, entry in self._entries.items():
                if key not in keep and entry.locked_until <= now:
                    victims.append(key)
                    if len(victims) == batch:
                        break
            for key in victims:
                del self._entries[key]
        if len(self._entries) + missing <= self._max_keys:
            return True
        self._saturated_until = min(
            (e.locked_until for e in self._entries.values() if e.locked_until > now),
            default=0.0,
        )
        return False

    def _saturated_retry_after(self, now: float) -> int:
        wait = self._saturated_until - now
        return max(1, math.ceil(wait)) if wait > 0 else 1


@lru_cache
def get_lookup_limiter() -> LookupLimiter:
    """Process-wide limiter built from settings (override in tests)."""
    settings = get_settings()
    return LookupLimiter(
        max_failures_per_ip=settings.lookup_max_failures_per_ip,
        max_failures_per_ticket=settings.lookup_max_failures_per_ticket,
        max_failures_per_flight=settings.lookup_max_failures_per_flight,
        window_seconds=settings.lookup_window_seconds,
        lockout_seconds=settings.lookup_lockout_seconds,
    )
