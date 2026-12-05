"""Enumerations stored as VARCHAR with CHECK constraints (ADR-0007)."""

from datetime import timedelta
from enum import StrEnum


class UserRole(StrEnum):
    PASSENGER = "passenger"
    AGENT = "agent"
    SUPERVISOR = "supervisor"


class BagStatus(StrEnum):
    REGISTRADO = "registrado"
    EN_TRANSITO = "en_transito"
    RETRASADO = "retrasado"
    LLEGADO = "llegado"
    ENTREGADO = "entregado"
    EXTRAVIADO = "extraviado"


class ClaimType(StrEnum):
    RETRASADA = "retrasada"
    EXTRAVIADA = "extraviada"
    DANADA = "danada"


class ClaimStatus(StrEnum):
    ABIERTO = "abierto"
    EN_REVISION = "en_revision"
    RESUELTO = "resuelto"
    RECHAZADO = "rechazado"


OPEN_CLAIM_STATUSES = (ClaimStatus.ABIERTO, ClaimStatus.EN_REVISION)
CLOSED_CLAIM_STATUSES = (ClaimStatus.RESUELTO, ClaimStatus.RECHAZADO)
# BR-08: a claim still open after this long is overdue.
OVERDUE_AFTER = timedelta(hours=48)


def sql_in_list(values) -> str:
    """Render enum values as a SQL literal list, e.g. `'a', 'b'`."""
    return ", ".join(f"'{v.value}'" for v in values)
