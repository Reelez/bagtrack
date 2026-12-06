from fastapi.testclient import TestClient

from app.core.exceptions import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)
from app.main import create_app


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_domain_errors_map_to_http_codes() -> None:
    application = create_app()

    @application.get("/_boom/{kind}")
    def boom(kind: str) -> None:
        errors = {
            "not_found": NotFoundError("missing"),
            "conflict": ConflictError("dup"),
            "rule": BusinessRuleError("rule"),
            "denied": PermissionDeniedError("no"),
        }
        raise errors[kind]

    test_client = TestClient(application)
    expected = {"not_found": 404, "conflict": 409, "rule": 422, "denied": 403}
    for kind, status_code in expected.items():
        response = test_client.get(f"/_boom/{kind}")
        assert response.status_code == status_code
        assert "detail" in response.json()
