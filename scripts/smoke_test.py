"""Deployment smoke test for BagTrack (issue #29, rewritten in issue #84).

Usage:
    python scripts/smoke_test.py [--base-url URL] [--mailhog-url URL]
                                 [--skip-mailhog] [--check-throttling]

Uses only the Python standard library. It expects a running stack whose database
was loaded with `python -m app.seed` (staff users with the public demo password
and the PUBLIC demo tickets listed in the README). The passenger flow has no
account (ADR-0009): the script looks the ticket up with its purchase code and ID
document and uses the ticket token for everything else.

Every run registers a fresh bag with a random tag code on the demo ticket `Q4K7MZ`
(which has an email, so MailHog receives the messages), so it can be repeated
without clearing data (BR-06 allows one open claim per bag).

Throttling (BR-12): the uniform-404 step produces two failed lookups from this IP
(one wrong ID document and one unknown ticket). The default limit is 10 failures
per IP in 15 minutes, so do not run the script more than four times in 15 minutes
or the demo tickets are locked for that IP until the window passes (a 429 is
reported as FAIL with its `Retry-After`). The optional `--check-throttling` step
locks a THROWAWAY random ticket code, never a demo ticket, but adds five more
failures to the IP counter: run it alone, not several times in a row.

`--skip-mailhog` skips the MailHog step (for local runs without MailHog).

Each step prints PASS, FAIL or SKIP. The process exits with 0 only when no step
fails.
"""

import argparse
import json
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta
from email.header import decode_header, make_header
from typing import NamedTuple

DEMO_PASSWORD = "Demo12345"  # noqa: S105  # public seed credential (README)
AGENT_EMAIL = "agent1@example.com"
SUPERVISOR_EMAIL = "supervisor@example.com"
# Public demo data (see the README): a ticket with email and its ID document.
DEMO_TICKET = "Q4K7MZ"
DEMO_CEDULA = "PA1234567"
DEMO_PASSENGER = "Ana Pérez"
DEMO_EMAIL = "ana.perez@example.com"
DEMO_ROUTE_BAG = "BT-900002"  # registered and loaded: two events
WRONG_CEDULA = "8-999-9999"
UNKNOWN_TICKET = "ZZZZZZ"
TICKET_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
API_PREFIX = "/api/v1"
TIMEOUT_SECONDS = 10
LOOKUP_FAILURE_LIMIT_PER_TICKET = 5  # default of LOOKUP_MAX_FAILURES_PER_TICKET


class SmokeError(Exception):
    """A smoke step failed; the message is printed after FAIL."""


class SkipStep(Exception):  # noqa: N818  # control flow, not an error
    """A step was skipped on purpose; the message is printed after SKIP."""


class Response(NamedTuple):
    status: int
    body: object
    headers: dict[str, str]


def send(
    method: str,
    url: str,
    *,
    token: str | None = None,
    body: dict | None = None,
) -> Response:
    """Send one JSON request and return status, decoded body and headers."""
    if urllib.parse.urlparse(url).scheme not in ("http", "https"):
        raise SmokeError(f"unsupported URL scheme in {url}")
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:  # noqa: S310  # nosec B310
            status, raw, reply = resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as exc:
        status, raw, reply = exc.code, exc.read(), dict(exc.headers)
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SmokeError(f"{method} {url} unreachable: {exc}") from exc
    try:
        decoded = json.loads(raw) if raw else None
    except ValueError:
        decoded = raw.decode(errors="replace")
    return Response(status, decoded, {k.lower(): v for k, v in reply.items()})


def request(
    method: str,
    url: str,
    *,
    token: str | None = None,
    body: dict | None = None,
    expected: int = 200,
) -> object:
    """Send one JSON request, check the status and return the decoded body."""
    response = send(method, url, token=token, body=body)
    if response.status != expected:
        raise SmokeError(
            f"{method} {url} returned {response.status}, expected {expected}: "
            f"{str(response.body)[:200]}"
        )
    return response.body


class Smoke:
    def __init__(
        self,
        base_url: str,
        mailhog_url: str,
        *,
        skip_mailhog: bool = False,
        check_throttling: bool = False,
    ) -> None:
        self.base = base_url.rstrip("/")
        self.mailhog = mailhog_url.rstrip("/")
        self.skip_mailhog = skip_mailhog
        self.check_throttling = check_throttling
        self.staff: dict[str, str] = {}
        self.ticket_token = ""
        self.failures = 0
        self.skipped = 0
        rng = random.SystemRandom()
        self.tag_code = f"BT-{rng.randint(100000, 899999)}"
        self.throwaway_ticket = "".join(rng.choice(TICKET_ALPHABET) for _ in range(6))
        self.bag_id = 0
        self.claim_id = 0

    def step(self, name: str, action: Callable[[], str]) -> None:
        try:
            detail = action()
        except SkipStep as exc:
            self.skipped += 1
            print(f"SKIP  {name}: {exc}")
            return
        except (SmokeError, KeyError, IndexError, TypeError, ValueError) as exc:
            self.failures += 1
            reason = str(exc) if isinstance(exc, SmokeError) else repr(exc)
            print(f"FAIL  {name}: {reason}")
            return
        print(f"PASS  {name}" + (f" ({detail})" if detail else ""))

    def api(self, method: str, path: str, role: str | None = None, **kwargs):
        """Call as staff (`role`), with the ticket token (`"ticket"`) or open."""
        if role == "ticket":
            token = self.ticket_token
        else:
            token = self.staff[role] if role else None
        prefix = "" if path == "/health" else API_PREFIX
        return request(method, f"{self.base}{prefix}{path}", token=token, **kwargs)

    def lookup(self, ticket_code: str, cedula: str) -> Response:
        return send(
            "POST",
            f"{self.base}{API_PREFIX}/tracking/lookup",
            body={"ticket_code": ticket_code, "cedula": cedula},
        )

    def lookup_demo(self) -> dict:
        """Look the demo ticket up and keep the fresh ticket token."""
        response = self.lookup(DEMO_TICKET, DEMO_CEDULA)
        if response.status == 429:
            retry = response.headers.get("retry-after", "?")
            raise SmokeError(
                f"lookup locked (429, Retry-After {retry} s): too many failed "
                "lookups from this IP; wait and run again"
            )
        if response.status == 404:
            raise SmokeError(
                f"demo ticket {DEMO_TICKET} not found: run `python -m app.seed` "
                "(with the same ID_HASH_KEY as the server)"
            )
        if response.status != 200:
            raise SmokeError(f"lookup returned {response.status}: {response.body}")
        data = response.body
        self.ticket_token = data["access_token"]
        return data

    # --- steps -----------------------------------------------------------------

    def health(self) -> str:
        data = self.api("GET", "/health")
        if data != {"status": "ok"}:
            raise SmokeError(f"unexpected body {data}")
        return "status ok"

    def login(self, role: str, email: str) -> Callable[[], str]:
        def action() -> str:
            data = self.api(
                "POST", "/auth/login", body={"email": email, "password": DEMO_PASSWORD}
            )
            if data["user"]["role"] != role:
                raise SmokeError(f"role is {data['user']['role']}, expected {role}")
            self.staff[role] = data["access_token"]
            return f"{email} as {role}"

        return action

    def lookup_succeeds(self) -> str:
        data = self.lookup_demo()
        ticket = data["ticket"]
        if ticket["ticket_code"] != DEMO_TICKET or not ticket["email_notifications"]:
            raise SmokeError(f"unexpected ticket {ticket}")
        if ticket["passenger_name"] != DEMO_PASSENGER or data["expires_in"] <= 0:
            raise SmokeError(f"unexpected lookup {ticket} / {data['expires_in']}")
        if "cedula" in json.dumps(data).lower():
            raise SmokeError("the lookup response mentions the ID document")
        return f"{ticket['passenger_name']}, {len(data['bags'])} bags"

    def lookup_by_flight_succeeds(self) -> str:
        """ADR-0010: same ticket, found by flight number, passport and flight date.

        The date is derived from the departure the first lookup returned (UTC), in
        Panama time (UTC-5), so the step works whenever the seed was loaded.
        """
        data = self.lookup_demo()
        flight = data["ticket"]["flight"]
        departure = datetime.fromisoformat(
            flight["departure_at"].replace("Z", "+00:00")
        )
        day = (departure - timedelta(hours=5)).date().isoformat()
        response = send(
            "POST",
            f"{self.base}{API_PREFIX}/tracking/lookup-by-flight",
            body={
                "flight_number": flight["number"].lower(),
                "cedula": DEMO_CEDULA,
                "flight_date": day,
            },
        )
        if response.status != 200:
            raise SmokeError(f"lookup by flight returned {response.status}")
        found = response.body
        if found["ticket"]["ticket_code"] != DEMO_TICKET:
            raise SmokeError("lookup by flight found another ticket")
        if DEMO_CEDULA in json.dumps(found):
            raise SmokeError("the lookup response mentions the ID document")
        self.ticket_token = found["access_token"]
        return f"{flight['number']} on {day}: {len(found['bags'])} bags"

    def lookup_failure_is_uniform(self) -> str:
        wrong = self.lookup(DEMO_TICKET, WRONG_CEDULA)
        unknown = self.lookup(UNKNOWN_TICKET, DEMO_CEDULA)
        if (wrong.status, unknown.status) != (404, 404):
            raise SmokeError(
                f"expected 404 and 404, got {wrong.status} and {unknown.status}"
            )
        if wrong.body != unknown.body:
            raise SmokeError(f"bodies differ: {wrong.body} / {unknown.body}")
        return "wrong ID document and unknown ticket return the same 404 body"

    def tracking_bags_and_route(self) -> str:
        self.lookup_demo()
        summary = self.api("GET", "/tracking/ticket", "ticket")
        if summary["ticket_code"] != DEMO_TICKET:
            raise SmokeError(f"unexpected ticket summary {summary}")
        bags = self.api("GET", "/tracking/bags", "ticket")
        route_bag = next((b for b in bags if b["tag_code"] == DEMO_ROUTE_BAG), None)
        if route_bag is None:
            raise SmokeError(f"{DEMO_ROUTE_BAG} is not among {len(bags)} bags")
        detail = self.api("GET", f"/tracking/bags/{route_bag['id']}", "ticket")
        events = detail["events"]
        if len(events) < 2 or not all(e["location"] for e in events):
            raise SmokeError(f"route without locations: {events}")
        if any("created_by" in e for e in events):
            raise SmokeError("route exposes staff identity")
        route = " > ".join(e["location"] for e in events)
        return f"{len(bags)} bags; {DEMO_ROUTE_BAG}: {route}"

    def tracking_denies_other_tokens(self) -> str:
        """The ticket token is rejected by staff endpoints and vice versa."""
        request(
            "GET",
            f"{self.base}{API_PREFIX}/bags",
            token=self.ticket_token,
            expected=401,
        )
        request(
            "GET",
            f"{self.base}{API_PREFIX}/tracking/bags",
            token=self.staff["agent"],
            expected=401,
        )
        return "401 in both directions"

    def register_bag(self) -> str:
        """The agent registers a fresh bag by ticket code and delays it (BR-03)."""
        bag = self.api(
            "POST",
            "/bags",
            "agent",
            expected=201,
            body={
                "tag_code": self.tag_code,
                "ticket_code": DEMO_TICKET,
                "description": "Smoke test suitcase",
                "location": "PTY - Mostrador de registro",
            },
        )
        if bag["ticket_code"] != DEMO_TICKET or bag["status"] != "registrado":
            raise SmokeError(f"unexpected bag {bag}")
        self.bag_id = bag["id"]
        for status, location in (
            ("en_transito", "PTY - Carga en aeronave CM101"),
            ("retrasado", "MIA - Sala de llegadas"),
        ):
            self.api(
                "POST",
                f"/bags/{self.bag_id}/events",
                "agent",
                expected=201,
                body={"status": status, "location": location},
            )
        return f"{self.tag_code} -> retrasado"

    def passenger_sees_the_new_bag(self) -> str:
        self.lookup_demo()
        detail = self.api("GET", f"/tracking/bags/{self.bag_id}", "ticket")
        route = [e["status"] for e in detail["events"]]
        if detail["status"] != "retrasado" or route != [
            "registrado",
            "en_transito",
            "retrasado",
        ]:
            raise SmokeError(f"unexpected bag {detail['status']} / {route}")
        return f"{self.tag_code} is {detail['status']} at {detail['current_location']}"

    def passenger_creates_claim(self) -> str:
        claim = self.api(
            "POST",
            "/tracking/claims",
            "ticket",
            expected=201,
            body={
                "bag_id": self.bag_id,
                "type": "retrasada",
                "description": "Smoke test claim: the bag did not arrive.",
            },
        )
        if claim["status"] != "abierto" or claim["bag_tag_code"] != self.tag_code:
            raise SmokeError(f"unexpected claim {claim}")
        self.claim_id = claim["id"]
        return f"claim #{self.claim_id} abierto"

    def agent_resolves_claim(self) -> str:
        claims = self.api("GET", "/claims?status=abierto&limit=200", "agent")
        mine = next((c for c in claims if c["id"] == self.claim_id), None)
        if mine is None or mine["ticket_code"] != DEMO_TICKET:
            raise SmokeError(f"claim #{self.claim_id} is not in the staff list")
        self.api(
            "PATCH",
            f"/claims/{self.claim_id}/status",
            "agent",
            expected=422,
            body={"status": "resuelto"},
        )  # BR-07: a final status needs a comment
        claim = self.api(
            "PATCH",
            f"/claims/{self.claim_id}/status",
            "agent",
            body={
                "status": "resuelto",
                "comment": "Smoke test: bag located and delivered.",
            },
        )
        if claim["status"] != "resuelto":
            raise SmokeError(f"claim status is {claim['status']}")
        return f"claim #{self.claim_id} resuelto (422 without a comment first)"

    def passenger_sees_claim_status(self) -> str:
        self.lookup_demo()
        claim = self.api("GET", f"/tracking/claims/{self.claim_id}", "ticket")
        if claim["status"] != "resuelto" or "Smoke test" not in (
            claim["resolution_note"] or ""
        ):
            raise SmokeError(f"unexpected claim {claim}")
        bag = self.api("GET", f"/tracking/bags/{self.bag_id}", "ticket")
        if bag["open_claim_id"] is not None:
            raise SmokeError("the resolved claim is still reported as open")
        return f"claim #{self.claim_id} resuelto with the staff comment"

    def staff_sees_notifications(self) -> str:
        notes = self.api(
            "GET", f"/notifications?ticket_code={DEMO_TICKET}&limit=200", "agent"
        )
        mine = [n for n in notes if n["related_claim_id"] == self.claim_id]
        if len(mine) != 2:
            raise SmokeError(f"expected 2 claim notifications, found {len(mine)}")
        unsent = [n["id"] for n in mine if n["sent_at"] is None]
        if unsent:
            raise SmokeError(f"notifications without sent_at: {unsent}")
        if {n["recipient_email"] for n in mine} != {DEMO_EMAIL}:
            raise SmokeError("unexpected recipients")
        return "2 claim notifications, both with sent_at"

    def mailhog_delivery(self) -> str:
        if self.skip_mailhog:
            raise SkipStep("--skip-mailhog")
        wanted = {
            f"Reclamo registrado para la maleta {self.tag_code}",
            f"Actualización de tu reclamo #{self.claim_id}",
        }
        found: set[str] = set()
        for _ in range(5):  # SMTP delivery is synchronous; retry only for slow hosts
            data = request("GET", f"{self.mailhog}/api/v2/messages?limit=200")
            for msg in data["items"]:
                recipients = [
                    f"{to['Mailbox']}@{to['Domain']}".lower() for to in msg["To"]
                ]
                subject = str(
                    make_header(decode_header(msg["Content"]["Headers"]["Subject"][0]))
                )
                if DEMO_EMAIL in recipients and subject in wanted:
                    found.add(subject)
            if found == wanted:
                return f"{len(found)} messages to {DEMO_EMAIL}"
            time.sleep(1)
        raise SmokeError(
            f"messages missing in MailHog: {ascii(sorted(wanted - found))}"
        )

    def supervisor_dashboard(self) -> str:
        data = self.api("GET", "/dashboard", "supervisor")
        total_bags = sum(data["bags_by_status"].values())
        if total_bags < 1 or "overdue_claims" not in data:
            raise SmokeError(f"dashboard has no data: {data}")
        request(
            "GET",
            f"{self.base}{API_PREFIX}/dashboard",
            token=self.staff["agent"],
            expected=403,
        )
        return (
            f"{total_bags} bags, {data['open_claims']} open claims, "
            f"{data['overdue_claims']['count']} overdue; agent gets 403"
        )

    def throttling(self) -> str:
        """Lock a random throwaway ticket code (never a demo ticket) with 404s."""
        if not self.check_throttling:
            raise SkipStep("use --check-throttling (adds 5 failures to this IP)")
        for attempt in range(LOOKUP_FAILURE_LIMIT_PER_TICKET):
            response = self.lookup(self.throwaway_ticket, DEMO_CEDULA)
            if response.status != 404:
                raise SmokeError(f"attempt {attempt + 1} returned {response.status}")
        locked = self.lookup(self.throwaway_ticket, DEMO_CEDULA)
        if locked.status != 429 or "retry-after" not in locked.headers:
            raise SmokeError(
                f"expected 429 with Retry-After, got {locked.status} {locked.headers}"
            )
        retry_after = locked.headers["retry-after"]
        return (
            f"429 after {LOOKUP_FAILURE_LIMIT_PER_TICKET} failures, "
            f"Retry-After {retry_after} s"
        )

    def run(self) -> int:
        steps: list[tuple[str, Callable[[], str]]] = [
            ("GET /health", self.health),
            ("login agent", self.login("agent", AGENT_EMAIL)),
            ("login supervisor", self.login("supervisor", SUPERVISOR_EMAIL)),
            ("lookup with ticket code and ID document", self.lookup_succeeds),
            (
                "lookup with flight number, ID document and date",
                self.lookup_by_flight_succeeds,
            ),
            (
                "wrong ID document looks like an unknown ticket",
                self.lookup_failure_is_uniform,
            ),
            ("tracking: bags and route of a bag", self.tracking_bags_and_route),
            ("token types are not interchangeable", self.tracking_denies_other_tokens),
            ("agent registers a bag by ticket code and delays it", self.register_bag),
            (
                "passenger sees the new bag and its route",
                self.passenger_sees_the_new_bag,
            ),
            (
                "passenger files a claim with the ticket token",
                self.passenger_creates_claim,
            ),
            ("agent resolves the claim with a comment", self.agent_resolves_claim),
            (
                "passenger sees the claim status through tracking",
                self.passenger_sees_claim_status,
            ),
            ("staff outbox has the claim notifications", self.staff_sees_notifications),
            ("MailHog received the emails", self.mailhog_delivery),
            ("supervisor reads the dashboard", self.supervisor_dashboard),
            ("lookup throttling on a throwaway ticket (optional)", self.throttling),
        ]
        for name, action in steps:
            self.step(name, action)
        total = len(steps)
        passed = total - self.failures - self.skipped
        print(
            f"\n{passed}/{total} steps passed, {self.skipped} skipped, "
            f"{self.failures} failed."
        )
        return 1 if self.failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BagTrack deployment smoke test.")
    parser.add_argument("--base-url", default="http://localhost:8001")
    parser.add_argument("--mailhog-url", default="http://localhost:8025")
    parser.add_argument(
        "--skip-mailhog", action="store_true", help="skip the MailHog step"
    )
    parser.add_argument(
        "--check-throttling",
        action="store_true",
        help="also lock a throwaway ticket code (adds 5 failures to this IP)",
    )
    args = parser.parse_args(argv)
    return Smoke(
        args.base_url,
        args.mailhog_url,
        skip_mailhog=args.skip_mailhog,
        check_throttling=args.check_throttling,
    ).run()


if __name__ == "__main__":
    sys.exit(main())
