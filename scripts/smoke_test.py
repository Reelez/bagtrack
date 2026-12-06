"""Deployment smoke test for BagTrack (issue #29, Phase 7).

Usage: python scripts/smoke_test.py [--base-url URL] [--mailhog-url URL]

Uses only the Python standard library. It expects a running stack whose database
was loaded with `python -m app.seed` (demo users, password `Demo12345`). Every
run registers a fresh bag with a random tag code for `ana@example.com`, so it can
be repeated without clearing data (BR-06 allows one open claim per bag).

Each step prints PASS or FAIL. The process exits with 0 only when all steps pass.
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
from email.header import decode_header, make_header

DEMO_PASSWORD = "Demo12345"  # noqa: S105  # public seed credential (README)
PASSENGER_EMAIL = "ana@example.com"
AGENT_EMAIL = "agent1@example.com"
SUPERVISOR_EMAIL = "supervisor@example.com"
SEED_FLIGHT = "CM101"
API_PREFIX = "/api/v1"
TIMEOUT_SECONDS = 10


class SmokeError(Exception):
    """A smoke step failed; the message is printed after FAIL."""


def request(
    method: str,
    url: str,
    *,
    token: str | None = None,
    body: dict | None = None,
    expected: int = 200,
) -> object:
    """Send one JSON request and return the decoded body, checking the status."""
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
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        status, raw = exc.code, exc.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SmokeError(f"{method} {url} unreachable: {exc}") from exc
    if status != expected:
        raise SmokeError(
            f"{method} {url} returned {status}, expected {expected}: "
            f"{raw[:200].decode(errors='replace')}"
        )
    return json.loads(raw) if raw else None


class Smoke:
    def __init__(self, base_url: str, mailhog_url: str) -> None:
        self.base = base_url.rstrip("/")
        self.mailhog = mailhog_url.rstrip("/")
        self.tokens: dict[str, str] = {}
        self.failures = 0
        self.tag_code = f"BT-{random.SystemRandom().randint(100000, 899999)}"
        self.bag_id = 0
        self.claim_id = 0

    def step(self, name: str, action: Callable[[], str]) -> None:
        try:
            detail = action()
        except (SmokeError, KeyError, IndexError, TypeError, ValueError) as exc:
            self.failures += 1
            reason = str(exc) if isinstance(exc, SmokeError) else repr(exc)
            print(f"FAIL  {name}: {reason}")
            return
        print(f"PASS  {name}" + (f" ({detail})" if detail else ""))

    def api(self, method: str, path: str, role: str | None = None, **kwargs):
        token = self.tokens[role] if role else None
        prefix = "" if path == "/health" else API_PREFIX
        return request(method, f"{self.base}{prefix}{path}", token=token, **kwargs)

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
            self.tokens[role] = data["access_token"]
            return f"{email} as {role}"

        return action

    def register_bag(self) -> str:
        """The agent registers a fresh bag and moves it to `retrasado` (BR-03)."""
        bag = self.api(
            "POST",
            "/bags",
            "agent",
            expected=201,
            body={
                "tag_code": self.tag_code,
                "owner_email": PASSENGER_EMAIL,
                "flight_number": SEED_FLIGHT,
                "description": "Smoke test suitcase",
            },
        )
        self.bag_id = bag["id"]
        for status, location in (
            ("en_transito", "Smoke sorting hall"),
            ("retrasado", "Smoke sorting hall"),
        ):
            self.api(
                "POST",
                f"/bags/{self.bag_id}/events",
                "agent",
                expected=201,
                body={"status": status, "location": location},
            )
        return f"{self.tag_code} -> retrasado"

    def passenger_lists_bags(self) -> str:
        bags = self.api("GET", "/bags", "passenger")
        if not any(b["id"] == self.bag_id for b in bags):
            raise SmokeError("the new bag is missing from the passenger list")
        return f"{len(bags)} bags"

    def passenger_views_bag(self) -> str:
        bag = self.api("GET", f"/bags/{self.bag_id}", "passenger")
        if bag["tag_code"] != self.tag_code or bag["status"] != "retrasado":
            raise SmokeError(f"unexpected bag {bag}")
        return f"{bag['tag_code']} is {bag['status']}"

    def passenger_creates_claim(self) -> str:
        claim = self.api(
            "POST",
            "/claims",
            "passenger",
            expected=201,
            body={
                "bag_id": self.bag_id,
                "type": "retrasada",
                "description": "Smoke test claim: the bag did not arrive.",
            },
        )
        if claim["status"] != "abierto":
            raise SmokeError(f"claim status is {claim['status']}")
        self.claim_id = claim["id"]
        return f"claim #{self.claim_id} abierto"

    def agent_changes_claim(self) -> str:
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
        return f"claim #{self.claim_id} resuelto"

    def passenger_notifications(self) -> str:
        notes = self.api("GET", "/notifications?limit=200", "passenger")
        mine = [n for n in notes if n["related_claim_id"] == self.claim_id]
        if len(mine) != 2:
            raise SmokeError(f"expected 2 claim notifications, found {len(mine)}")
        unsent = [n["id"] for n in mine if n["sent_at"] is None]
        if unsent:
            raise SmokeError(f"notifications without sent_at: {unsent}")
        return "2 notifications, both with sent_at"

    def mailhog_delivery(self) -> str:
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
                if PASSENGER_EMAIL in recipients and subject in wanted:
                    found.add(subject)
            if found == wanted:
                return f"{len(found)} messages to {PASSENGER_EMAIL}"
            time.sleep(1)
        raise SmokeError(
            f"messages missing in MailHog: {ascii(sorted(wanted - found))}"
        )

    def supervisor_dashboard(self) -> str:
        data = self.api("GET", "/dashboard", "supervisor")
        total_bags = sum(data["bags_by_status"].values())
        if total_bags < 1 or "overdue_claims" not in data:
            raise SmokeError(f"dashboard has no data: {data}")
        return (
            f"{total_bags} bags, {data['open_claims']} open claims, "
            f"{data['overdue_claims']['count']} overdue"
        )

    def run(self) -> int:
        steps: list[tuple[str, Callable[[], str]]] = [
            ("GET /health", self.health),
            ("login passenger", self.login("passenger", PASSENGER_EMAIL)),
            ("login agent", self.login("agent", AGENT_EMAIL)),
            ("login supervisor", self.login("supervisor", SUPERVISOR_EMAIL)),
            ("agent registers a bag and delays it", self.register_bag),
            ("passenger lists bags", self.passenger_lists_bags),
            ("passenger views the bag", self.passenger_views_bag),
            ("passenger creates a claim", self.passenger_creates_claim),
            ("agent resolves the claim with a comment", self.agent_changes_claim),
            ("passenger sees claim notifications", self.passenger_notifications),
            ("MailHog received the emails", self.mailhog_delivery),
            ("supervisor reads the dashboard", self.supervisor_dashboard),
        ]
        for name, action in steps:
            self.step(name, action)
        total = len(steps)
        print(f"\n{total - self.failures}/{total} steps passed.")
        return 1 if self.failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BagTrack deployment smoke test.")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--mailhog-url", default="http://localhost:8025")
    args = parser.parse_args(argv)
    return Smoke(args.base_url, args.mailhog_url).run()


if __name__ == "__main__":
    sys.exit(main())
