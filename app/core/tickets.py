"""Ticket code and ID document helpers (ADR-0009).

The same normalization runs on the server for every input (lookup, staff forms,
seed). The ID document ("cedula") is never stored or logged in clear: only its
HMAC-SHA256 digest, keyed with `ID_HASH_KEY`, is kept.
"""

import hashlib
import hmac
import re
import unicodedata

from app.core.config import get_settings

# Alphabet without 0, O, 1 and I (32 symbols) to avoid look-alike characters.
TICKET_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TICKET_CODE_LENGTH = 6
TICKET_CODE_PATTERN = r"^[A-HJ-NP-Z2-9]{6}$"
CEDULA_PATTERN = r"^[A-Z0-9]{4,20}$"
CEDULA_HASH_LENGTH = 64

_TICKET_CODE_RE = re.compile(TICKET_CODE_PATTERN)
_CEDULA_RE = re.compile(CEDULA_PATTERN)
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


def hash_cedula(raw: str) -> str:
    """HMAC-SHA256 (hex, 64 chars) of the normalized ID document."""
    return _digest(normalize_cedula(raw))


def _digest(normalized_cedula: str) -> str:
    key = get_settings().id_hash_key.encode("utf-8")
    return hmac.new(key, normalized_cedula.encode("utf-8"), hashlib.sha256).hexdigest()
