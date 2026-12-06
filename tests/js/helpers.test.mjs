// Unit tests for the pure browser-free helpers. Run by pytest when Node is available.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import path from "node:path";

const jsDir = path.resolve(import.meta.dirname, "../../app/static/js");
const load = (name) => import(pathToFileURL(path.join(jsDir, name)).href);

const auth = await load("auth.js");
const rules = await load("rules.js");
const api = await load("api.js");

// Role redirection (ADR-0008): each role has a home inside its own portal.
assert.equal(auth.homeFor("passenger"), "/passenger/bags");
assert.equal(auth.homeFor("agent"), "/admin/bags");
assert.equal(auth.homeFor("supervisor"), "/admin/dashboard");
assert.equal(auth.homeFor("unknown"), "/login");

// Portals own roles; the login of each portal is distinct.
assert.equal(auth.portalForRole("passenger"), "public");
assert.equal(auth.portalForRole("agent"), "admin");
assert.equal(auth.portalForRole("supervisor"), "admin");
assert.equal(auth.loginPathFor("public"), "/login");
assert.equal(auth.loginPathFor("admin"), "/admin/login");
assert.equal(auth.loginPathFor("other"), "/login");
assert.equal(auth.currentPortal(), "public"); // no document in Node

// Login role check: a rejected account carries a message, and is never saved. The public
// portal's message never links or names the admin portal; the admin one links to the public login.
assert.deepEqual(auth.checkLoginRole("public", "passenger"), { ok: true });
assert.deepEqual(auth.checkLoginRole("admin", "agent"), { ok: true });
assert.deepEqual(auth.checkLoginRole("admin", "supervisor"), { ok: true });
assert.deepEqual(auth.checkLoginRole("public", "agent"), {
  ok: false,
  message: "Esta cuenta no puede iniciar sesión en este portal.",
});
assert.equal(auth.checkLoginRole("public", "supervisor").ok, false);
assert.deepEqual(auth.checkLoginRole("admin", "passenger"), {
  ok: false,
  message: "Esta cuenta es de pasajero. Ingresa por el portal público.",
  href: "/login",
  linkText: "Ir al portal público",
});

// Access decisions: anonymous goes to the login of the portal, the other portal's
// role goes to that portal's entry, the right portal with the wrong role goes home.
assert.deepEqual(auth.resolveAccess(null, ["passenger"]), { ok: false, redirect: "/login" });
assert.deepEqual(auth.resolveAccess(null, ["passenger"], "public"), { ok: false, redirect: "/login" });
assert.deepEqual(auth.resolveAccess(null, ["agent", "supervisor"], "admin"), { ok: false, redirect: "/admin/login" });
assert.deepEqual(auth.resolveAccess({ role: "passenger" }, ["passenger"], "public"), { ok: true });
assert.deepEqual(auth.resolveAccess({ role: "agent" }, ["passenger"], "public"), { ok: false, redirect: "/admin" });
assert.deepEqual(auth.resolveAccess({ role: "supervisor" }, ["passenger"], "public"), { ok: false, redirect: "/admin" });
assert.deepEqual(auth.resolveAccess({ role: "passenger" }, ["agent", "supervisor"], "admin"), { ok: false, redirect: "/" });
assert.deepEqual(auth.resolveAccess({ role: "agent" }, ["supervisor"], "admin"), { ok: false, redirect: "/admin/bags" });
assert.deepEqual(auth.resolveAccess({ role: "supervisor" }, ["agent", "supervisor"], "admin"), { ok: true });

assert.equal(auth.detailPath("passenger", "bag", 7), "/passenger/bags/view?id=7");
assert.equal(auth.detailPath("agent", "claim", 3), "/admin/claims/view?id=3");
assert.equal(auth.detailPath("supervisor", "bag", 4), "/admin/bags/view?id=4");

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

console.log("helpers ok");
