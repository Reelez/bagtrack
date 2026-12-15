"""Ticket code and ID document helpers (ADR-0009).

The same normalization runs on the server for every input (lookup, staff forms,
seed). The ID document ("cedula") is never stored or logged in clear: only its
HMAC-SHA256 digest, keyed with `ID_HASH_KEY`, is kept, plus a masked form (last 4
characters) for staff display.
"""

import hashlib
import hmac
import re
import unicodedata
from datetime import UTC, date, datetime, time, timedelta, timezone

from app.core.config import get_settings

# Alphabet without 0, O, 1 and I (32 symbols) to avoid look-alike characters.
TICKET_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TICKET_CODE_LENGTH = 6
TICKET_CODE_PATTERN = r"^[A-HJ-NP-Z2-9]{6}$"
CEDULA_PATTERN = r"^[A-Z0-9]{4,20}$"
# Airline designator (2 letters or digits) plus a flight number of 1 to 4 digits.
FLIGHT_NUMBER_PATTERN = r"^[A-Z0-9]{2}[0-9]{1,4}$"
# Local time of the public lookup by flight (ADR-0010): Panama, UTC-5 all year (it
# has no daylight saving time), so a fixed offset needs no tz database.
LOOKUP_TIMEZONE = timezone(timedelta(hours=-5), "America/Panama")
CEDULA_HASH_LENGTH = 64
PASSPORT_MASKED_LENGTH = 32
PASSPORT_VISIBLE_CHARS = 4

_TICKET_CODE_RE = re.compile(TICKET_CODE_PATTERN)
_CEDULA_RE = re.compile(CEDULA_PATTERN)
_FLIGHT_NUMBER_RE = re.compile(FLIGHT_NUMBER_PATTERN)
# Whitespace plus the ASCII hyphen and the common Unicode dashes and minus sign.
_SEPARATORS_RE = re.compile(r"[\s\-\u2010-\u2015\u2212]+")


def _squash(value: str) -> str:
    """NFKC, drop spaces and hyphens, upper-case."""
    return _SEPARATORS_RE.sub("", unicodedata.normalize("NFKC", value)).upper()


def normalize_ticket_code(raw: str) -> str:
    """Return the canonical ticket code or raise `ValueError` when malformed."""
    code = _squash(raw)
    if not _TICKET_CODE_RE.fullmatch(code):
        raise ValueError("ticket_code must have 6 characters (letters and digits)")
    return code


def normalize_cedula(raw: str) -> str:
    """Return the canonical ID document or raise `ValueError` when malformed."""
    cedula = _squash(raw)
    if not _CEDULA_RE.fullmatch(cedula):
        raise ValueError("ID document must have 4 to 20 letters or digits")
    return cedula


def normalize_flight_number(raw: str) -> str:
    """Return the canonical flight number ("cm 101" -> "CM101") or raise."""
    number = _squash(raw)
    if not _FLIGHT_NUMBER_RE.fullmatch(number):
        raise ValueError("flight number must be 2 letters or digits and 1 to 4 digits")
    return number


def flight_date_window(day: date) -> tuple[datetime, datetime]:
    """UTC interval `[start, end)` of a calendar day in the lookup time zone.

    The passenger types the departure date as printed on the ticket, in Panama
    time (ADR-0010); flights are stored in UTC, so a day is a 24-hour UTC interval.
    """
    start = datetime.combine(day, time.min, tzinfo=LOOKUP_TIMEZONE).astimezone(UTC)
    return start, start + timedelta(days=1)


def hash_cedula(raw: str) -> str:
    """HMAC-SHA256 (hex, 64 chars) of the normalized ID document."""
    return _digest(normalize_cedula(raw))


def mask_cedula(normalized: str) -> str:
    """Mask a normalized ID document, keeping at most its last 4 characters.

    The result is stored for staff display; the full value is never kept. At least
    half of the characters stay hidden, so a short document shows fewer than 4
    (5 characters show 2, 7 show 3, 8 or more show 4). A value of 4 characters or
    fewer is masked completely so nothing is revealed.
    """
    if len(normalized) <= PASSPORT_VISIBLE_CHARS:
        return "*" * PASSPORT_VISIBLE_CHARS
    visible = min(PASSPORT_VISIBLE_CHARS, len(normalized) // 2)
    return "*" * (len(normalized) - visible) + normalized[-visible:]


def _digest(normalized_cedula: str) -> str:
    key = get_settings().id_hash_key.encode("utf-8")
    return hmac.new(key, normalized_cedula.encode("utf-8"), hashlib.sha256).hexdigest()
