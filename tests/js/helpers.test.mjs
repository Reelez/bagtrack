// Unit tests for the pure browser-free helpers. Run by pytest when Node is available.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import path from "node:path";

const jsDir = path.resolve(import.meta.dirname, "../../app/static/js");
const load = (name) => import(pathToFileURL(path.join(jsDir, name)).href);

const auth = await load("auth.js");
const rules = await load("rules.js");
const api = await load("api.js");

// Role redirection (ADR-0008, ADR-0009): only staff have a home; the public portal has no login.
assert.equal(auth.homeFor("agent"), "/admin/bags");
assert.equal(auth.homeFor("supervisor"), "/admin/dashboard");
assert.equal(auth.homeFor("unknown"), "/admin/login");
assert.equal(auth.homeFor("passenger"), "/admin/login"); // the role no longer exists

// Portals: staff roles belong to admin, anything else to the public portal. Without a
// session the public portal returns to the landing page (the lookup form).
assert.equal(auth.portalForRole("agent"), "admin");
assert.equal(auth.portalForRole("supervisor"), "admin");
assert.equal(auth.portalForRole("passenger"), "public");
assert.deepEqual(auth.PORTAL_ROLES.public, []);
assert.equal(auth.loginPathFor("public"), "/");
assert.equal(auth.loginPathFor("admin"), "/admin/login");
assert.equal(auth.loginPathFor("other"), "/");
assert.equal(auth.currentPortal(), "public"); // no document in Node

// Staff login role check: a rejected account carries a message and is never saved.
assert.deepEqual(auth.checkLoginRole("agent"), { ok: true });
assert.deepEqual(auth.checkLoginRole("supervisor"), { ok: true });
assert.equal(auth.checkLoginRole("passenger").ok, false);
assert.equal(auth.checkLoginRole(undefined).ok, false);

// Staff access decisions: anonymous goes to the staff login; the wrong role goes home.
assert.deepEqual(auth.resolveAccess(null, ["agent", "supervisor"]), { ok: false, redirect: "/admin/login" });
assert.deepEqual(auth.resolveAccess({ role: "agent" }, ["supervisor"]), { ok: false, redirect: "/admin/bags" });
assert.deepEqual(auth.resolveAccess({ role: "supervisor" }, ["agent", "supervisor"]), { ok: true });
assert.deepEqual(auth.resolveAccess({ role: "agent" }, ["agent", "supervisor"]), { ok: true });

assert.equal(auth.detailPath("claim", 3), "/admin/claims/view?id=3");
assert.equal(auth.detailPath("bag", 4), "/admin/bags/view?id=4");

// Ticket lookup session: a fake sessionStorage, only the token and the summary are kept.
const store = new Map();
globalThis.sessionStorage = {
  getItem: (key) => (store.has(key) ? store.get(key) : null),
  setItem: (key, value) => store.set(key, String(value)),
  removeItem: (key) => store.delete(key),
};
const summary = {
  ticket_code: "Q4K7MZ",
  passenger_name: "Ana Pérez",
  flight: { id: 1, number: "CM123", origin: "PTY", destination: "MIA", departure_at: "2026-12-04T13:30:00Z" },
  email_notifications: true,
};
assert.equal(auth.hasTicketSession(), false);
assert.equal(auth.getTicketSummary(), null);
auth.saveTicketSession({ access_token: "tok", ticket: summary, bags: [{ id: 1 }], cedula: "must-not-be-kept" });
assert.equal(auth.hasTicketSession(), true);
assert.equal(auth.getTicketToken(), "tok");
assert.deepEqual(auth.getTicketSummary(), summary);
assert.deepEqual([...store.keys()].sort(), ["bagtrack_ticket", "bagtrack_ticket_token"]);
assert.ok(![...store.values()].some((value) => value.includes("must-not-be-kept")));
// The API client sends the lookup token on the public portal and the staff token on admin.
auth.saveSession({ access_token: "staff", user: { role: "agent", name: "A" } });
assert.equal(auth.tokenForPortal("public"), "tok");
assert.equal(auth.tokenForPortal("admin"), "staff");
assert.equal(auth.hasSession(), true);
// A damaged summary is ignored instead of breaking the page.
store.set("bagtrack_ticket", "{not json");
assert.equal(auth.getTicketSummary(), null);
// A 401 drops the session of its own portal only and names where to go.
assert.equal(auth.expireSession("public"), "/?expired=1");
assert.equal(auth.hasTicketSession(), false);
assert.equal(auth.hasSession(), true);
assert.equal(auth.expireSession("admin"), "/admin/login?expired=1");
assert.equal(auth.hasSession(), false);
assert.equal(store.size, 0);

// Claim eligibility (BR-05) and transitions (BR-03, ADR-0006).
assert.deepEqual(rules.claimTypesForBag("retrasado"), ["retrasada"]);
assert.deepEqual(rules.claimTypesForBag("extraviado"), ["extraviada"]);
assert.deepEqual(rules.claimTypesForBag("llegado"), ["danada"]);
assert.deepEqual(rules.claimTypesForBag("entregado"), ["danada"]);
assert.deepEqual(rules.claimTypesForBag("registrado"), []);
assert.deepEqual(rules.claimTypesForBag("en_transito"), []);
assert.deepEqual(rules.nextBagStatuses("entregado"), []);
assert.deepEqual(rules.nextBagStatuses("en_transito"), ["llegado", "retrasado", "extraviado"]);
assert.deepEqual(rules.nextClaimStatuses("abierto"), ["en_revision", "resuelto", "rechazado"]);
assert.deepEqual(rules.nextClaimStatuses("resuelto"), []);
assert.equal(rules.commentRequiredFor("resuelto"), true);
assert.equal(rules.commentRequiredFor("en_revision"), false);

// What the passenger is offered on the bag screen (BR-05, BR-06): visual aid only.
assert.deepEqual(rules.claimOffer("retrasado", null), { kind: "claim" });
assert.deepEqual(rules.claimOffer("extraviado", null), { kind: "claim" });
assert.deepEqual(rules.claimOffer("llegado", null), { kind: "damage" });
assert.deepEqual(rules.claimOffer("entregado", null), { kind: "damage" });
assert.deepEqual(rules.claimOffer("registrado", null), { kind: "wait" });
assert.deepEqual(rules.claimOffer("en_transito", null), { kind: "wait" });
assert.deepEqual(rules.claimOffer("retrasado", 12), { kind: "open", claimId: 12 });
assert.deepEqual(rules.claimOffer("en_transito", 5), { kind: "open", claimId: 5 });

// Per-bag claim action: enabled only when eligible, with a reason otherwise.
assert.deepEqual(rules.claimEligibility("retrasado", null), {
  state: "available",
  label: "Presentar reclamo",
  types: ["retrasada"],
});
assert.deepEqual(rules.claimEligibility("extraviado", null).types, ["extraviada"]);
assert.deepEqual(rules.claimEligibility("entregado", null), {
  state: "available",
  label: "Reportar daño",
  types: ["danada"],
});
for (const status of ["registrado", "en_transito"]) {
  assert.deepEqual(rules.claimEligibility(status, null), {
    state: "unavailable",
    reason: rules.CLAIM_UNAVAILABLE_REASON,
  });
}
assert.match(rules.CLAIM_UNAVAILABLE_REASON, /^Disponible cuando/);
assert.deepEqual(rules.claimEligibility("llegado", 7), { state: "open", claimId: 7 });

// Validators.
assert.ok(rules.TAG_CODE_PATTERN.test("BT-123456"));
assert.ok(!rules.TAG_CODE_PATTERN.test("BT-12345"));
assert.ok(!rules.TAG_CODE_PATTERN.test("XX-123456"));
assert.ok(rules.isValidEmail("ana@example.com"));
assert.ok(!rules.isValidEmail("ana@"));
assert.equal(rules.byteLength("ñ"), 2);

// Query string builder skips empty values and encodes the rest.
assert.equal(api.buildQuery({ status: "", limit: 50, offset: 0 }), "?limit=50&offset=0");
assert.equal(api.buildQuery({ a: "x y" }), "?a=x+y");
assert.equal(api.buildQuery({}), "");

// A bfcache-restored page without a session must leave; a normal load must not.
assert.equal(auth.shouldLeaveOnPageShow(true, false), true);
assert.equal(auth.shouldLeaveOnPageShow(true, true), false);
assert.equal(auth.shouldLeaveOnPageShow(false, false), false);

// Retry-After header: whole seconds only; the ApiError carries it for the 429 countdown.
assert.equal(api.parseRetryAfter("900"), 900);
assert.equal(api.parseRetryAfter(" 30 "), 30);
assert.equal(api.parseRetryAfter(null), null);
assert.equal(api.parseRetryAfter("soon"), null);
assert.equal(api.parseRetryAfter("-5"), null);
assert.equal(new api.ApiError(429, "x", 60).retryAfter, 60);
assert.equal(new api.ApiError(404, "x").retryAfter, null);

console.log("helpers ok");
