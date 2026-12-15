// Unit tests for the pure logic of the "I lost my bag" flow (ADR-0010): validation of the
// flight number, passport and date, the lookup error mapping and the claim choices per bag.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import path from "node:path";

const jsDir = path.resolve(import.meta.dirname, "../../app/static/js");
const load = (name) => import(pathToFileURL(path.join(jsDir, name)).href);

const r = await load("lost-bag-rules.js");
const m = await load("messages.js");

// ---- Flight number: case, spaces, hyphens ----
for (const raw of ["CM101", "cm101", "cm 101", " Cm-101 ", "ＣＭ１０１", "c-m 1-0-1"]) {
  assert.deepEqual(r.validateFlightNumber(raw), { ok: true, value: "CM101" }, raw);
}
assert.equal(r.normalizeFlightNumber(null), "");
assert.deepEqual(r.validateFlightNumber("9w 1"), { ok: true, value: "9W1" });
assert.deepEqual(r.validateFlightNumber(""), { ok: false, message: r.FLIGHT_NUMBER_MESSAGES.empty });
assert.deepEqual(r.validateFlightNumber(" - "), { ok: false, message: r.FLIGHT_NUMBER_MESSAGES.empty });
for (const raw of ["C", "CM", "CM12345", "CMABC", "C1", "CM#101", "CM 10 1 01"]) {
  assert.equal(r.validateFlightNumber(raw).message, r.FLIGHT_NUMBER_MESSAGES.invalid, raw);
}

// ---- Flight date: a real calendar day, YYYY-MM-DD ----
assert.deepEqual(r.validateFlightDate("2026-12-14"), { ok: true, value: "2026-12-14" });
assert.deepEqual(r.validateFlightDate(" 2028-02-29 "), { ok: true, value: "2028-02-29" });
assert.equal(r.validateFlightDate("").message, r.FLIGHT_DATE_MESSAGES.empty);
assert.equal(r.validateFlightDate(null).message, r.FLIGHT_DATE_MESSAGES.empty);
for (const raw of ["14/12/2026", "2026-13-01", "2026-02-30", "2027-02-29", "2026-12-14T10:00", "1999-12-31", "2101-01-01", "soon"]) {
  assert.equal(r.validateFlightDate(raw).message, r.FLIGHT_DATE_MESSAGES.invalid, raw);
}

// ---- Whole form ----
assert.deepEqual(r.validateLostBag("cm 101", "pa-123 4567", "2026-12-14"), {
  ok: true,
  payload: { flight_number: "CM101", cedula: "PA1234567", flight_date: "2026-12-14" },
});
const bad = r.validateLostBag("", "ab", "");
assert.equal(bad.ok, false);
assert.deepEqual(Object.keys(bad.errors).sort(), ["cedula", "flight_date", "flight_number"]);
assert.equal(r.validateLostBag("CM101", "PA1234567", "").errors.flight_date, r.FLIGHT_DATE_MESSAGES.empty);
assert.deepEqual(Object.keys(r.validateLostBag("CM101", "PA1234567", "2026-12-14")), ["ok", "payload"]);

// ---- Error mapping: the 404 is uniform and never names a field ----
const notFound = r.describeFlightLookupError({ status: 404 });
assert.equal(notFound.kind, "notfound");
assert.equal(notFound.message, r.NOT_FOUND_FLIGHT_MESSAGE);
assert.deepEqual(notFound.fields, {});
assert.equal(notFound.clearCedula, true);

const locked = r.describeFlightLookupError({ status: 429, retryAfter: 900 });
assert.equal(locked.kind, "locked");
assert.equal(locked.retryAfter, 900);
assert.equal(locked.message, m.lockoutMessage(900));
assert.equal(locked.clearCedula, true);
assert.equal(r.describeFlightLookupError({ status: 429 }).retryAfter, null);

const invalid = r.describeFlightLookupError({
  status: 422,
  detail: [
    { loc: ["body", "flight_number"], msg: "x" },
    { loc: ["body", "flight_date"], msg: "x" },
    { loc: ["body", "cedula"], msg: "x" },
  ],
});
assert.equal(invalid.kind, "validation");
assert.deepEqual(invalid.fields, {
  flight_number: r.FLIGHT_NUMBER_MESSAGES.invalid,
  flight_date: r.FLIGHT_DATE_MESSAGES.invalid,
  cedula: "Revisa tu número de pasaporte. Debe tener entre 4 y 20 letras o números.",
});
assert.equal(r.describeFlightLookupError({ status: 422, detail: [] }).message, "Revisa los datos e inténtalo de nuevo.");
assert.equal(r.describeFlightLookupError({ status: 0 }).kind, "network");
assert.equal(r.describeFlightLookupError({ status: 500 }).kind, "server");
assert.equal(r.describeFlightLookupError({ status: 500 }).message, m.SERVER_MESSAGE);
assert.equal(r.describeFlightLookupError(null).kind, "server");

// ---- Found bags text ----
assert.equal(r.foundBagsText(1), "Encontramos 1 maleta registrada a tu nombre");
assert.equal(r.foundBagsText(3), "Encontramos 3 maletas registradas a tu nombre");
assert.equal(r.foundBagsText(0), "No encontramos maletas registradas a tu nombre en este vuelo");
assert.equal(r.foundBagsText(undefined), "No encontramos maletas registradas a tu nombre en este vuelo");

// ---- Claim choices per bag (BR-05, BR-06) ----
const delayed = r.claimChoices("retrasado", null);
assert.equal(delayed.state, "available");
assert.equal(delayed.defaultType, "retrasada");
assert.deepEqual(
  delayed.options.map((o) => [o.type, o.enabled]),
  [["retrasada", true], ["extraviada", false], ["danada", false]],
);
assert.deepEqual(r.claimChoices("extraviado", undefined).options.map((o) => o.enabled), [false, true, false]);
for (const status of ["llegado", "entregado"]) {
  const choice = r.claimChoices(status, null);
  assert.equal(choice.defaultType, "danada", status);
  assert.deepEqual(choice.options.map((o) => o.enabled), [false, false, true], status);
}
for (const status of ["registrado", "en_transito"]) {
  const choice = r.claimChoices(status, null);
  assert.equal(choice.state, "unavailable", status);
  assert.ok(choice.reason.length > 10);
}
// An open claim wins over any status.
assert.deepEqual(r.claimChoices("retrasado", 7), { state: "open", claimId: 7 });
assert.deepEqual(r.claimChoices("registrado", 0), { state: "open", claimId: 0 });

// ---- Links: ids and a claim type only, never personal data ----
assert.equal(r.claimNewPath(12, "danada"), "/track/claims/new?bag_id=12&type=danada&from=lost-bag");
assert.equal(r.claimViewPath(5), "/track/claims/view?id=5");
assert.equal(r.claimNewPath("1&x", "a b"), "/track/claims/new?bag_id=1%26x&type=a%20b&from=lost-bag");
assert.equal(r.LOST_BAG_PATH, "/lost-bag");

// ---- Preselection read by the claim form ----
assert.deepEqual(r.parseClaimPreselect("retrasada", "lost-bag", ["retrasada"]), { type: "retrasada", fromLostBag: true });
assert.deepEqual(r.parseClaimPreselect("danada", "lost-bag", ["retrasada"]), { type: null, fromLostBag: true });
assert.deepEqual(r.parseClaimPreselect(null, null, ["danada"]), { type: null, fromLostBag: false });
assert.deepEqual(r.parseClaimPreselect("danada", "elsewhere", ["danada"]), { type: "danada", fromLostBag: false });

// ---- Copy: no voseo, no emojis ----
const copy = [
  ...Object.values(r.FLIGHT_NUMBER_MESSAGES),
  ...Object.values(r.FLIGHT_DATE_MESSAGES),
  r.NOT_FOUND_FLIGHT_MESSAGE,
  r.foundBagsText(2),
].join(" ");
assert.ok(!/\b(vos|tenés|querés|podés|sos)\b/i.test(copy));
assert.ok(!/\p{Extended_Pictographic}/u.test(copy));

console.log("lost-bag ok");
