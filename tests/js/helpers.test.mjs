// Unit tests for the pure browser-free helpers. Run by pytest when Node is available.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import path from "node:path";

const jsDir = path.resolve(import.meta.dirname, "../../app/static/js");
const load = (name) => import(pathToFileURL(path.join(jsDir, name)).href);

const auth = await load("auth.js");
const rules = await load("rules.js");
const api = await load("api.js");

// Role redirection (section 2.1 of ux-flows.md).
assert.equal(auth.homeFor("passenger"), "/passenger/bags");
assert.equal(auth.homeFor("agent"), "/staff/bags");
assert.equal(auth.homeFor("supervisor"), "/supervisor/dashboard");
assert.equal(auth.homeFor("unknown"), "/login");

// Access decisions: anonymous goes to login, wrong role goes to its own home.
assert.deepEqual(auth.resolveAccess(null, ["passenger"]), { ok: false, redirect: "/login" });
assert.deepEqual(auth.resolveAccess({ role: "passenger" }, ["passenger"]), { ok: true });
assert.deepEqual(auth.resolveAccess({ role: "agent" }, ["passenger"]), { ok: false, redirect: "/staff/bags" });
assert.deepEqual(auth.resolveAccess({ role: "agent" }, ["supervisor"]), { ok: false, redirect: "/staff/bags" });
assert.deepEqual(auth.resolveAccess({ role: "supervisor" }, ["agent", "supervisor"]), { ok: true });

assert.equal(auth.detailPath("passenger", "bag", 7), "/passenger/bags/view?id=7");
assert.equal(auth.detailPath("agent", "claim", 3), "/staff/claims/view?id=3");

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
