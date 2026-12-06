"""Failed-attempt limiter of the public ticket lookup (BR-12, ADR-0009).

Counts failed lookups per client IP and per normalized ticket code (whether or not
the ticket exists, so the limiter reveals nothing). When a counter reaches its limit
inside the window, that key is locked for `lockout_seconds`; while locked, even
correct data is refused. A success resets only the ticket-code counter.

State lives in the memory of one process: it is lost on restart and not shared
between replicas (documented limit of ADR-0009). The clock is injectable so tests
can advance time, and memory is bounded: expired entries are pruned and the number
of keys is capped.
"""

import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from app.core.config import get_settings

DEFAULT_MAX_KEYS = 10_000


@dataclass
class _Entry:
    window_start: float
    failures: int = 0
    locked_until: float = 0.0


class LookupLimiter:
    """Thread-safe fixed-window failure counter with temporary lockout."""

    def __init__(
        self,
        *,
        max_failures_per_ip: int,
        max_failures_per_ticket: int,
        window_seconds: float,
        lockout_seconds: float,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = DEFAULT_MAX_KEYS,
    ) -> None:
        self._max_ip = max_failures_per_ip
        self._max_ticket = max_failures_per_ticket
        self._window = window_seconds
        self._lockout = lockout_seconds
        self._clock = clock
        self._max_keys = max_keys
        self._entries: dict[tuple[str, str], _Entry] = {}
        self._lock = threading.Lock()

    def retry_after(self, ip: str, ticket_code: str) -> int | None:
        """Seconds until the lookup is allowed again, or None when not locked."""
        now = self._clock()
        with self._lock:
            remaining = max(
                self._remaining(("ip", ip), now),
                self._remaining(("ticket", ticket_code), now),
            )
        return math.ceil(remaining) if remaining > 0 else None

    def record_failure(self, ip: str, ticket_code: str) -> None:
        """Count one failed lookup against the IP and the ticket code."""
        now = self._clock()
        with self._lock:
            self._count(("ip", ip), self._max_ip, now)
            self._count(("ticket", ticket_code), self._max_ticket, now)

    def reset_ticket(self, ticket_code: str) -> None:
        """A verified lookup clears the ticket-code counter (never the IP's)."""
        with self._lock:
            self._entries.pop(("ticket", ticket_code), None)

    def size(self) -> int:
        """Number of tracked keys (for tests and diagnostics)."""
        with self._lock:
            return len(self._entries)

    def _remaining(self, key: tuple[str, str], now: float) -> float:
        entry = self._entries.get(key)
        return entry.locked_until - now if entry is not None else 0.0

    def _count(self, key: tuple[str, str], limit: int, now: float) -> None:
        entry = self._entries.get(key)
        if entry is not None and self._is_stale(entry, now):
            del self._entries[key]
            entry = None
        if entry is None:
            self._make_room(now)
            entry = self._entries[key] = _Entry(window_start=now)
        entry.failures += 1
        if entry.failures >= limit:
            entry.locked_until = now + self._lockout

    def _is_stale(self, entry: _Entry, now: float) -> bool:
        """An expired lock, or an over window without lock, carries no information."""
        if entry.locked_until > now:
            return False
        expired_lock = entry.locked_until > 0
        return expired_lock or now - entry.window_start >= self._window

    def _make_room(self, now: float) -> None:
        if len(self._entries) < self._max_keys:
            return
        for key in [k for k, e in self._entries.items() if self._is_stale(e, now)]:
            del self._entries[key]
        if len(self._entries) >= self._max_keys:
            # Still full of live entries: drop the one that started first.
            oldest = min(self._entries, key=lambda k: self._entries[k].window_start)
            del self._entries[oldest]


@lru_cache
def get_lookup_limiter() -> LookupLimiter:
    """Process-wide limiter built from settings (override in tests)."""
    settings = get_settings()
    return LookupLimiter(
        max_failures_per_ip=settings.lookup_max_failures_per_ip,
        max_failures_per_ticket=settings.lookup_max_failures_per_ticket,
        window_seconds=settings.lookup_window_seconds,
        lockout_seconds=settings.lookup_lockout_seconds,
    )
