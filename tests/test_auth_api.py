"""RF-01: registration, login and role authorization (ADR-0002)."""

from datetime import UTC, datetime, timedelta

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.main import create_app
from app.models import User
from app.models.enums import UserRole
from app.routers.dependencies import get_current_user, require_roles
from tests.conftest import DEFAULT_PASSWORD

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
VALID = {"name": "Ana Perez", "email": "ana@example.com", "password": DEFAULT_PASSWORD}


def test_register_creates_passenger_with_hashed_password(
    client: TestClient, db: Session
) -> None:
    response = client.post(REGISTER, json=VALID)
    assert response.status_code == 201
    body = response.json()
    assert body["role"] == "passenger"
    assert body["email"] == "ana@example.com"
    assert "password" not in body and "password_hash" not in body
    stored = db.query(User).filter_by(email="ana@example.com").one()
    assert stored.password_hash != DEFAULT_PASSWORD
    assert stored.password_hash.startswith("$2")


def test_register_ignores_role_in_body(client: TestClient) -> None:
    response = client.post(REGISTER, json={**VALID, "role": "supervisor"})
    assert response.status_code == 201
    assert response.json()["role"] == "passenger"


def test_register_duplicate_email_returns_409_case_insensitive(
    client: TestClient,
) -> None:
    assert client.post(REGISTER, json=VALID).status_code == 201
    again = client.post(REGISTER, json={**VALID, "email": "ANA@example.com"})
    assert again.status_code == 409
    assert "detail" in again.json()


def test_register_validation_errors(client: TestClient) -> None:
    for payload in (
        {**VALID, "password": "short"},
        {**VALID, "email": "not-an-email"},
        {**VALID, "name": ""},
        {**VALID, "name": "   "},
        {**VALID, "password": "x" * 73},
        {**VALID, "password": "é" * 40},
        {"email": "a@example.com"},
    ):
        assert client.post(REGISTER, json=payload).status_code == 422, payload


def test_login_returns_jwt_with_expected_claims(client: TestClient) -> None:
    client.post(REGISTER, json=VALID)
    response = client.post(
        LOGIN, json={"email": "ana@example.com", "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == get_settings().jwt_expire_minutes * 60
    assert body["user"]["email"] == "ana@example.com"
    settings = get_settings()
    claims = jwt.decode(
        body["access_token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm]
    )
    assert claims["sub"] == str(body["user"]["id"])
    assert claims["role"] == "passenger"
    assert {"iat", "exp"} <= claims.keys()


def test_login_is_case_insensitive_on_email(client: TestClient) -> None:
    client.post(REGISTER, json=VALID)
    response = client.post(
        LOGIN, json={"email": "Ana@Example.com", "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 200


def test_login_wrong_password_and_unknown_email_share_message(
    client: TestClient,
) -> None:
    client.post(REGISTER, json=VALID)
    wrong = client.post(
        LOGIN, json={"email": "ana@example.com", "password": "Nope12345"}
    )
    unknown = client.post(
        LOGIN, json={"email": "ghost@example.com", "password": DEFAULT_PASSWORD}
    )
    for response in (wrong, unknown):
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
    assert wrong.json() == unknown.json()


def test_login_invalid_body_returns_422(client: TestClient) -> None:
    assert client.post(LOGIN, json={"email": "bad"}).status_code == 422


_STAFF = require_roles(UserRole.AGENT, UserRole.SUPERVISOR)
_SUPERVISOR = require_roles(UserRole.SUPERVISOR)


def _protected_app(db: Session) -> TestClient:
    application: FastAPI = create_app()

    def _override() -> object:
        yield db

    application.dependency_overrides[get_db] = _override

    @application.get("/_me")
    def me(user: User = Depends(get_current_user)) -> dict[str, str]:
        return {"role": user.role}

    @application.get("/_staff")
    def staff(user: User = Depends(_STAFF)):
        return {"role": user.role}

    @application.get("/_supervisor")
    def supervisor(user: User = Depends(_SUPERVISOR)):
        return {"role": user.role}

    return TestClient(application)


def test_missing_or_malformed_token_returns_401(db: Session) -> None:
    http = _protected_app(db)
    for headers in (
        {},
        {"Authorization": "Bearer garbage"},
        {"Authorization": "Basic abc"},
    ):
        response = http.get("/_me", headers=headers)
        assert response.status_code == 401, headers
        assert response.headers["www-authenticate"] == "Bearer"


def test_expired_token_returns_401(db: Session, make_user) -> None:
    from app.core.security import create_access_token

    user = make_user()
    token = create_access_token(user.id, user.role, expires_minutes=-1)
    response = _protected_app(db).get(
        "/_me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


def test_token_for_deleted_user_or_bad_subject_returns_401(db: Session) -> None:
    settings = get_settings()
    now = datetime.now(UTC)
    http = _protected_app(db)
    for sub in ("999", "not-a-number"):
        token = jwt.encode(
            {"sub": sub, "role": "passenger", "exp": now + timedelta(minutes=5)},
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        response = http.get("/_me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401, sub


def test_role_dependencies_allow_and_deny(db: Session, make_user, auth_headers) -> None:
    http = _protected_app(db)
    passenger = make_user("passenger")
    agent = make_user("agent")
    supervisor = make_user("supervisor")

    assert http.get("/_staff", headers=auth_headers(passenger)).status_code == 403
    assert http.get("/_staff", headers=auth_headers(agent)).status_code == 200
    assert http.get("/_staff", headers=auth_headers(supervisor)).status_code == 200
    assert http.get("/_supervisor", headers=auth_headers(agent)).status_code == 403
    assert http.get("/_supervisor", headers=auth_headers(supervisor)).status_code == 200
    assert http.get("/_staff").status_code == 401


def test_role_comes_from_database_not_from_token(db: Session, make_user) -> None:
    from app.core.security import create_access_token

    passenger = make_user("passenger")
    forged = create_access_token(passenger.id, "supervisor")
    response = _protected_app(db).get(
        "/_supervisor", headers={"Authorization": f"Bearer {forged}"}
    )
    assert response.status_code == 403


def test_register_maps_unique_violation_race_to_409(
    client: TestClient, make_user, monkeypatch
) -> None:
    """The pre-check passes but the unique constraint still catches a race."""
    from app.repositories import user_repository

    make_user("passenger", email="ana@example.com")
    monkeypatch.setattr(user_repository, "get_by_email", lambda _db, _email: None)
    response = client.post(REGISTER, json=VALID)
    assert response.status_code == 409
