"""Spanish display labels for domain enumerations.

Single source of truth for texts shown to people (notifications, emails). The
wording matches `app/static/js/labels.js`; a test keeps both in sync.
"""

BAG_STATUS_LABELS: dict[str, str] = {
    "registrado": "Registrado",
    "en_transito": "En tránsito",
    "retrasado": "Retrasado",
    "llegado": "Llegado",
    "entregado": "Entregado",
    "extraviado": "Extraviado",
}

CLAIM_STATUS_LABELS: dict[str, str] = {
    "abierto": "Abierto",
    "en_revision": "En revisión",
    "resuelto": "Resuelto",
    "rechazado": "Rechazado",
}

CLAIM_TYPE_LABELS: dict[str, str] = {
    "retrasada": "Retrasada",
    "extraviada": "Extraviada",
    "danada": "Dañada",
}


def _label(mapping: dict[str, str], value: str) -> str:
    return mapping.get(value, value)


def bag_status_label(value: str) -> str:
    return _label(BAG_STATUS_LABELS, value)


def claim_status_label(value: str) -> str:
    return _label(CLAIM_STATUS_LABELS, value)


def claim_type_label(value: str) -> str:
    return _label(CLAIM_TYPE_LABELS, value)
