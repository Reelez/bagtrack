"""Contract test: the real OpenAPI of the app must match docs/specs/api.md (section 9).

The endpoint table (section 2), the per-endpoint response codes (sections 3 to 7)
and the documented query parameters are parsed from the Markdown and compared with
`app.openapi()`. Allowed roles are not part of the OpenAPI schema, so they are
checked by behaviour: every role calls every endpoint and must get 403 exactly when
api.md does not list it. Any drift fails the test.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

API_DOC = Path(__file__).resolve().parents[1] / "docs" / "specs" / "api.md"
API_PREFIX = "/api/v1"
ROLES = ("agent", "supervisor")
# Access value of the ticket token (typ = "ticket") in the endpoint table.
TICKET_ACCESS = "ticket"
# Auxiliary public endpoint documented in section 1, outside the prefix.
EXTRA_PUBLIC_ROUTES = {("GET", "/health")}
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}

_ROW = re.compile(
    r"^\|\s*`(?P<method>[A-Z]+) (?P<path>/[^`]*)`\s*\|(?P<cells>.*)\|\s*$"
)
_HEADING = re.compile(r"^### (?P<method>GET|POST|PUT|PATCH|DELETE) (?P<path>/\S+)\s*$")


def _normalise(path: str) -> str:
    """Replace every path parameter name with a neutral placeholder."""
    return re.sub(r"\{[^}]+\}", "{id}", path)


def _section(text: str, title: str) -> str:
    start = text.index(f"## {title}")
    end = text.find("\n## ", start + 1)
    return text[start : end if end != -1 else len(text)]


def _parse_doc() -> dict:
    """Return endpoints, allowed roles, response codes and query params from api.md."""
    text = API_DOC.read_text(encoding="utf-8")
    enum_names = set(
        re.findall(r"^\| `(\w+)` \|", _section(text, "1. Convenciones generales"), re.M)
    )

    endpoints: dict[tuple[str, str], dict] = {}
    for line in _section(text, "2. Resumen de endpoints").splitlines():
        row = _ROW.match(line.strip())
        if row is None:
            continue
        cells = [c.strip() for c in row.group("cells").split("|")]
        roles_cell = cells[1]  # cells: RF, roles, description
        if roles_cell == "público":
            roles = None
        elif roles_cell == "ticket":
            roles = {TICKET_ACCESS}
        elif roles_cell.startswith("todos"):
            roles = set(ROLES)
        else:
            roles = {r for r in ROLES if r in roles_cell}
        endpoints[(row.group("method"), _normalise(row.group("path")))] = {
            "roles": roles,
            "codes": set(),
            "query": set(),
        }

    current = None
    body = text[text.index("## 3. ") : text.index("## 8. ")]
    for line in body.splitlines():
        heading = _HEADING.match(line)
        if heading:
            current = endpoints.get(
                (heading.group("method"), _normalise(heading.group("path")))
            )
            assert current is not None, f"heading without table row: {line}"
            continue
        if current is None:
            continue
        code = re.match(r"^\|\s*(\d{3})\s*\|", line)
        if code:
            current["codes"].add(code.group(1))
        elif "Parámetros" in line:
            # Only the first sentence lists the parameters; later ones mention roles.
            sentence = line[line.index("Parámetros") :].split(". ")[0]
            names = set(re.findall(r"`(\w+)`", sentence)) - enum_names
            current["query"] |= names
        elif line.startswith("## "):
            current = None
    return endpoints


DOC = _parse_doc()


def _openapi_operations(client: TestClient) -> dict[tuple[str, str], dict]:
    schema = client.get("/openapi.json").json()
    operations = {}
    for path, item in schema["paths"].items():
        for method, operation in item.items():
            if method in HTTP_METHODS:
                key = (method.upper(), _normalise(path.removeprefix(API_PREFIX)))
                operations[key] = operation
    return operations


def test_doc_table_is_parsed_and_complete() -> None:
    """Guard against a parser that silently reads nothing."""
    assert len(DOC) == 19
    assert all(entry["codes"] for entry in DOC.values())


def test_every_documented_endpoint_exists_and_no_public_route_is_undocumented(
    client: TestClient,
) -> None:
    operations = _openapi_operations(client)
    documented = set(DOC) | EXTRA_PUBLIC_ROUTES
    actual = set(operations)
    assert documented - actual == set(), "documented but missing in the code"
    assert actual - documented == set(), "present in the code but not documented"


def test_endpoints_live_under_the_documented_prefix(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    for path in paths:
        assert path == "/health" or path.startswith(API_PREFIX + "/"), path


@pytest.mark.parametrize("endpoint", sorted(DOC), ids=lambda e: f"{e[0]} {e[1]}")
def test_documented_response_codes_are_declared_in_openapi(
    client: TestClient, endpoint: tuple[str, str]
) -> None:
    operation = _openapi_operations(client)[endpoint]
    declared = set(operation["responses"])
    assert DOC[endpoint]["codes"] <= declared, (
        f"{endpoint}: documented {sorted(DOC[endpoint]['codes'])}, "
        f"declared {sorted(declared)}"
    )


@pytest.mark.parametrize("endpoint", sorted(DOC), ids=lambda e: f"{e[0]} {e[1]}")
def test_documented_query_parameters_match_openapi(
    client: TestClient, endpoint: tuple[str, str]
) -> None:
    operation = _openapi_operations(client)[endpoint]
    declared = {
        p["name"] for p in operation.get("parameters", []) if p["in"] == "query"
    }
    assert declared == DOC[endpoint]["query"]


def _concrete(path: str) -> str:
    return API_PREFIX + path.replace("{id}", "999999")


@pytest.mark.parametrize("endpoint", sorted(DOC), ids=lambda e: f"{e[0]} {e[1]}")
def test_documented_roles_match_the_authorization_of_the_code(
    client: TestClient,
    make_user,
    make_ticket,
    auth_headers,
    ticket_headers,
    endpoint: tuple[str, str],
) -> None:
    method, path = endpoint
    allowed = DOC[endpoint]["roles"]
    url = _concrete(path)

    def call(headers: dict[str, str]) -> int:
        return client.request(method, url, headers=headers, json={}).status_code

    if allowed is None:
        # Public: no credentials are required (an empty body yields 422, not 401).
        assert call({}) not in (401, 403)
        return

    assert call({}) == 401
    if allowed == {TICKET_ACCESS}:
        # Token isolation (ADR-0009): staff tokens never open ticket routes.
        for role in ROLES:
            assert call(auth_headers(make_user(role))) == 401, role
        assert call(ticket_headers(make_ticket())) not in (401, 403)
        return
    for role in ROLES:
        status_code = call(auth_headers(make_user(role)))
        if role in allowed:
            assert status_code not in (401, 403), f"{role} must be allowed"
        else:
            assert status_code == 403, f"{role} must be forbidden"


@pytest.mark.parametrize("endpoint", sorted(DOC), ids=lambda e: f"{e[0]} {e[1]}")
def test_ticket_token_is_rejected_on_every_non_public_endpoint(
    client: TestClient, make_ticket, ticket_headers, endpoint: tuple[str, str]
) -> None:
    """Token isolation (ADR-0009): a `typ = ticket` token never opens staff routes."""
    if DOC[endpoint]["roles"] in (None, {TICKET_ACCESS}):
        return
    method, path = endpoint
    response = client.request(
        method,
        _concrete(path),
        headers=ticket_headers(make_ticket()),
        json={},
    )
    assert response.status_code == 401
