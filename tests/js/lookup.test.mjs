// Unit tests for the public lookup logic: input normalization, validation, error
// mapping and the lockout countdown. Run by pytest when Node is available.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import path from "node:path";

const jsDir = path.resolve(import.meta.dirname, "../../app/static/js");
const load = (name) => import(pathToFileURL(path.join(jsDir, name)).href);

const n = await load("normalize.js");
const m = await load("messages.js");
const labels = await load("labels.js");

// ---- Ticket code: case, spaces, hyphens and look-alike characters ----
for (const raw of ["Q4K7MZ", "q4k7mz", " q4k-7mz ", "Q4K 7MZ", "q-4-k-7-m-z", "Q4K\u20137MZ", "Ｑ４Ｋ７ＭＺ"]) {
  assert.deepEqual(n.validateTicketCode(raw), { ok: true, value: "Q4K7MZ" }, raw);
}
assert.equal(n.normalizeTicketCode("  ab-cd 23 "), "ABCD23");
assert.equal(n.normalizeTicketCode(null), "");
assert.equal(n.normalizeTicketCode(undefined), "");
assert.deepEqual(n.validateTicketCode(""), { ok: false, message: "Escribe el código de compra." });
assert.deepEqual(n.validateTicketCode(" - "), { ok: false, message: "Escribe el código de compra." });
assert.equal(n.validateTicketCode("ABC").message, n.TICKET_CODE_MESSAGES.length);
assert.equal(n.validateTicketCode("ABCDEFG").message, n.TICKET_CODE_MESSAGES.length);
assert.equal(n.validateTicketCode("ABC#EF").message, n.TICKET_CODE_MESSAGES.length);
for (const raw of ["QOK7MZ", "Q0K7MZ", "QIK7MZ", "Q1K7MZ", "qok7mz"]) {
  assert.equal(n.validateTicketCode(raw).message, n.TICKET_CODE_MESSAGES.lookAlike, raw);
}
// Too long wins over look-alike: the user must fix the length first.
assert.equal(n.validateTicketCode("Q0K7MZ9").message, n.TICKET_CODE_MESSAGES.length);

// ---- Cédula: with or without hyphens, spaces, letters for foreign documents ----
for (const raw of ["8-123-4567", "8 123 4567", "81234567", " 8-123 4567 "]) {
  assert.deepEqual(n.validateCedula(raw), { ok: true, value: "81234567" }, raw);
}
assert.deepEqual(n.validateCedula("pe-12-345"), { ok: true, value: "PE12345" });
assert.deepEqual(n.validateCedula("E-8-12345"), { ok: true, value: "E812345" });
// Passport numbers (any ID document) normalize the same way.
assert.deepEqual(n.validateCedula("PA1234567"), { ok: true, value: "PA1234567" });
assert.deepEqual(n.validateCedula("pa-123 4567"), { ok: true, value: "PA1234567" });
assert.deepEqual(n.validateCedula(""), { ok: false, message: "Escribe tu cédula o tu número de pasaporte." });
assert.deepEqual(n.validateCedula("   "), { ok: false, message: "Escribe tu cédula o tu número de pasaporte." });
for (const raw of ["123", "8-1", "12345678901234567890X", "8.123.4567", "8/123", "ab#cd"]) {
  assert.deepEqual(n.validateCedula(raw), { ok: false, message: "Revisa tu cédula o tu número de pasaporte. Debe tener entre 4 y 20 letras o números." }, raw);
}
assert.equal(n.validateCedula("1234").ok, true); // lower bound
assert.equal(n.validateCedula("12345678901234567890").ok, true); // upper bound (20)

// ---- Whole form ----
assert.deepEqual(n.validateLookup("q4k-7mz", "8-123-4567"), {
  ok: true,
  payload: { ticket_code: "Q4K7MZ", cedula: "81234567" },
});
assert.deepEqual(n.validateLookup("", ""), {
  ok: false,
  errors: { ticket_code: "Escribe el código de compra.", cedula: "Escribe tu cédula o tu número de pasaporte." },
});
assert.deepEqual(n.validateLookup("Q4K7MZ", "1").errors, { cedula: "Revisa tu cédula o tu número de pasaporte. Debe tener entre 4 y 20 letras o números." });

// ---- Lockout: minutes rounded up, plural, countdown ----
assert.equal(m.retryMinutes(900), 15);
assert.equal(m.retryMinutes(901), 16);
assert.equal(m.retryMinutes(1), 1);
assert.equal(m.retryMinutes(0), 1);
assert.equal(m.retryMinutes(-5), 1);
assert.equal(m.retryMinutes("abc"), 1);
assert.equal(
  m.lockoutMessage(900),
  "Hiciste varios intentos seguidos. Por seguridad, espera 15 minutos e inténtalo de nuevo.",
);
assert.equal(
  m.lockoutMessage(30),
  "Hiciste varios intentos seguidos. Por seguridad, espera 1 minuto e inténtalo de nuevo.",
);
assert.match(m.lockoutMessage(null), /espera unos minutos/);
assert.equal(m.formatCountdown(872), "14:32");
assert.equal(m.formatCountdown(60), "01:00");
assert.equal(m.formatCountdown(5), "00:05");
assert.equal(m.formatCountdown(-3), "00:00");
assert.equal(m.formatCountdown(0.2), "00:01");
assert.equal(m.secondsLeft(10_000, 4_500), 6);
assert.equal(m.secondsLeft(10_000, 10_000), 0);
assert.equal(m.secondsLeft(10_000, 12_000), 0);

// ---- Lookup error mapping ----
const lookup = (status, extra = {}) => m.describeLookupError({ status, detail: null, retryAfter: null, ...extra });
const notFound = lookup(404, { detail: "No encontramos una compra con ese código y ese documento." });
assert.equal(notFound.kind, "notfound");
assert.equal(notFound.message, m.NOT_FOUND_LOOKUP_MESSAGE);
assert.equal(notFound.clearCedula, true);
assert.equal(lookup(404, { detail: "otro texto" }).message, m.NOT_FOUND_LOOKUP_MESSAGE); // uniform, whatever the server says

const locked = lookup(429, { retryAfter: 840, detail: "Demasiados intentos fallidos." });
assert.equal(locked.kind, "locked");
assert.equal(locked.retryAfter, 840);
assert.match(locked.message, /espera 14 minutos/);
assert.equal(lookup(429).retryAfter, null);
assert.equal(lookup(429).kind, "locked");

const invalid = lookup(422, {
  detail: [
    { loc: ["body", "ticket_code"], msg: "Value error, bad" },
    { loc: ["body", "cedula"], msg: "String too short" },
  ],
});
assert.equal(invalid.kind, "validation");
assert.deepEqual(Object.keys(invalid.fields).sort(), ["cedula", "ticket_code"]);
assert.equal(invalid.fields.cedula, "Revisa tu cédula o tu número de pasaporte. Debe tener entre 4 y 20 letras o números.");
assert.ok(!JSON.stringify(invalid).includes("Value error"), "server English text is never shown");
assert.equal(lookup(422, { detail: "x" }).kind, "validation");
assert.deepEqual(lookup(422, { detail: "x" }).fields, {});

assert.equal(lookup(0, { detail: "network" }).kind, "network");
assert.equal(lookup(0).message, m.NETWORK_MESSAGE);
assert.equal(lookup(500).kind, "server");
assert.equal(lookup(500).message, m.SERVER_MESSAGE);
assert.equal(lookup(400).message, m.NETWORK_MESSAGE);
assert.equal(m.describeLookupError(null).kind, "server");
assert.equal(m.describeLookupError(undefined).message, m.NETWORK_MESSAGE);

// ---- Claim error mapping ----
assert.equal(m.claimErrorMessage({ status: 409 }), "Ya tienes un reclamo abierto para esta maleta.");
assert.match(m.claimErrorMessage({ status: 422, detail: "x" }), /no se puede presentar/);
assert.equal(m.claimErrorMessage({ status: 422, detail: [] }), "Revisa los datos del reclamo.");
assert.equal(m.claimErrorMessage({ status: 0 }), m.NETWORK_MESSAGE);
assert.match(m.claimErrorMessage({ status: 500 }), /No pudimos enviar/);

// ---- Passenger copy: a help text per status, no voseo ----
assert.deepEqual(Object.keys(labels.BAG_STATUS_HELP).sort(), Object.keys(labels.BAG_STATUS).sort());
assert.deepEqual(Object.keys(labels.CLAIM_STATUS_HELP).sort(), Object.keys(labels.CLAIM_STATUS).sort());
assert.equal(labels.routeText({ origin: "PTY", destination: "MIA" }), "PTY \u2192 MIA");
const everything = [
  ...Object.values(labels.BAG_STATUS_HELP),
  ...Object.values(labels.CLAIM_STATUS_HELP),
  ...Object.values(m).filter((value) => typeof value === "string"),
].join(" ");
assert.ok(!/\b(vos|tenés|querés|podés|sos)\b/i.test(everything));

console.log("lookup ok");
