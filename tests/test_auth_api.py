"""RF-01: staff login, token types and role authorization (ADR-0002, ADR-0009)."""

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

LOGIN = "/api/v1/auth/login"
EMAIL = "agent@example.com"


def test_ca16_register_endpoint_does_not_exist(client: TestClient) -> None:
    for method in ("post", "get", "put"):
        response = getattr(client, method)("/api/v1/auth/register")
        assert response.status_code in (404, 405), method
    assert "/api/v1/auth/register" not in client.get("/openapi.json").json()["paths"]


def test_ca16_database_rejects_the_passenger_role(db: Session) -> None:
    import pytest
    from sqlalchemy.exc import IntegrityError

    db.add(User(name="P", email="p@example.com", password_hash="x", role="passenger"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_user_roles_are_only_agent_and_supervisor() -> None:
    assert {role.value for role in UserRole} == {"agent", "supervisor"}


def test_ca16_login_authenticates_agent_and_supervisor(
    client: TestClient, make_user
) -> None:
    for role in ("agent", "supervisor"):
        user = make_user(role, email=f"{role}@example.com")
        response = client.post(
            LOGIN, json={"email": user.email, "password": DEFAULT_PASSWORD}
        )
        assert response.status_code == 200
        assert response.json()["user"]["role"] == role


def test_login_returns_staff_jwt_with_expected_claims(
    client: TestClient, make_user
) -> None:
    make_user("agent", email=EMAIL)
    response = client.post(LOGIN, json={"email": EMAIL, "password": DEFAULT_PASSWORD})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == get_settings().jwt_expire_minutes * 60
    assert body["user"]["email"] == EMAIL
    assert "password" not in body["user"] and "password_hash" not in body["user"]
    settings = get_settings()
    claims = jwt.decode(
        body["access_token"], settings.jwt_secret, algorithms=[settings.jwt_algorithm]
    )
    assert claims["sub"] == str(body["user"]["id"])
    assert claims["role"] == "agent"
    assert claims["typ"] == "staff"
    assert {"iat", "exp"} <= claims.keys()


def test_login_is_case_insensitive_on_email(client: TestClient, make_user) -> None:
    make_user("agent", email=EMAIL)
    response = client.post(
        LOGIN, json={"email": "Agent@Example.com", "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 200


def test_login_wrong_password_and_unknown_email_share_message(
    client: TestClient, make_user
) -> None:
    make_user("agent", email=EMAIL)
    wrong = client.post(LOGIN, json={"email": EMAIL, "password": "Nope12345"})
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
            {
                "sub": sub,
                "role": "agent",
                "typ": "staff",
                "exp": now + timedelta(minutes=5),
            },
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        response = http.get("/_me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401, sub


def test_role_dependencies_allow_and_deny(db: Session, make_user, auth_headers) -> None:
    http = _protected_app(db)
    agent = make_user("agent")
    supervisor = make_user("supervisor")

    assert http.get("/_staff", headers=auth_headers(agent)).status_code == 200
    assert http.get("/_staff", headers=auth_headers(supervisor)).status_code == 200
    assert http.get("/_supervisor", headers=auth_headers(agent)).status_code == 403
    assert http.get("/_supervisor", headers=auth_headers(supervisor)).status_code == 200
    assert http.get("/_staff").status_code == 401


def test_role_comes_from_database_not_from_token(db: Session, make_user) -> None:
    from app.core.security import create_access_token

    agent = make_user("agent")
    forged = create_access_token(agent.id, "supervisor")
    response = _protected_app(db).get(
        "/_supervisor", headers={"Authorization": f"Bearer {forged}"}
    )
    assert response.status_code == 403


def _forged(user_id: int, **claims) -> dict[str, str]:
    settings = get_settings()
    payload = {
        "sub": str(user_id),
        "role": "agent",
        "exp": datetime.now(UTC) + timedelta(minutes=5),
        **claims,
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return {"Authorization": f"Bearer {token}"}


def test_staff_dependency_rejects_tokens_without_or_with_other_typ(
    db: Session, make_user
) -> None:
    http = _protected_app(db)
    agent = make_user("agent")

    assert http.get("/_me", headers=_forged(agent.id, typ="staff")).status_code == 200
    # Issued by the previous version (no `typ`) and of another type: both 401.
    for headers in (
        _forged(agent.id),
        _forged(agent.id, typ="ticket"),
        _forged(agent.id, typ="other"),
    ):
        response = http.get("/_me", headers=headers)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"


def test_ticket_token_is_rejected_on_every_staff_endpoint(
    client: TestClient, make_ticket
) -> None:
    """Half of the token isolation rule: a `typ = ticket` token is not staff."""
    ticket = make_ticket()
    headers = _forged(ticket.id, typ="ticket")
    headers_no_role = {
        "Authorization": "Bearer "
        + jwt.encode(
            {
                "sub": str(ticket.id),
                "typ": "ticket",
                "exp": datetime.now(UTC) + timedelta(minutes=5),
            },
            get_settings().jwt_secret,
            algorithm=get_settings().jwt_algorithm,
        )
    }
    calls = [
        ("GET", "/api/v1/bags"),
        ("GET", "/api/v1/bags/1"),
        ("POST", "/api/v1/bags"),
        ("POST", "/api/v1/bags/1/events"),
        ("GET", "/api/v1/bags/1/events"),
        ("GET", "/api/v1/claims"),
        ("GET", "/api/v1/claims/1"),
        ("PATCH", "/api/v1/claims/1/status"),
        ("GET", "/api/v1/notifications"),
        ("GET", "/api/v1/dashboard"),
        ("GET", f"/api/v1/tickets/{ticket.ticket_code}"),
    ]
    for method, url in calls:
        for token_headers in (headers, headers_no_role):
            response = client.request(method, url, headers=token_headers, json={})
            assert response.status_code == 401, (method, url)
