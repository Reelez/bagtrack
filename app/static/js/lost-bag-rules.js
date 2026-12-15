// Pure logic of the public "I lost my bag" flow (ADR-0010): validation of the flight
// number, passport and date, the error mapping of POST /tracking/lookup-by-flight and the
// claim-type choices per bag. Mirrors app/core/tickets.py as a convenience for the user:
// the server is authoritative. Free of browser globals so it can be unit tested.
import { lockoutMessage, NETWORK_MESSAGE, SERVER_MESSAGE } from "./messages.js";
import { CEDULA_MESSAGES, squash, validateCedula } from "./normalize.js";
import { claimEligibility } from "./rules.js";

// Airline designator (2 letters or digits) plus 1 to 4 digits, as in the server.
const FLIGHT_NUMBER_PATTERN = /^[A-Z0-9]{2}[0-9]{1,4}$/;
const ISO_DATE_PATTERN = /^(\d{4})-(\d{2})-(\d{2})$/;

export const MAX_FLIGHT_NUMBER_INPUT = 20;
export const MIN_FLIGHT_YEAR = 2000;
export const MAX_FLIGHT_YEAR = 2100;

export const FLIGHT_NUMBER_MESSAGES = {
  empty: "Escribe el número de vuelo.",
  invalid: "Revisa el número de vuelo. Lleva 2 letras o números y de 1 a 4 dígitos, por ejemplo CM101.",
};

export const FLIGHT_DATE_MESSAGES = {
  empty: "Elige la fecha del vuelo.",
  invalid: "Revisa la fecha del vuelo. Elige el día, el mes y el año de la salida.",
};

export const NOT_FOUND_FLIGHT_MESSAGE =
  "No encontramos una compra con ese número de vuelo, ese número de pasaporte y esa fecha. Revisa los datos e inténtalo de nuevo.";

/** Same rules as the purchase ID lookup: NFKC, no spaces or hyphens, upper case. */
export function normalizeFlightNumber(raw) {
  return squash(raw);
}

/** Returns {ok: true, value} or {ok: false, message}. */
export function validateFlightNumber(raw) {
  const value = normalizeFlightNumber(raw);
  if (value.length === 0) return { ok: false, message: FLIGHT_NUMBER_MESSAGES.empty };
  if (!FLIGHT_NUMBER_PATTERN.test(value)) return { ok: false, message: FLIGHT_NUMBER_MESSAGES.invalid };
  return { ok: true, value };
}

/** The date input yields "YYYY-MM-DD". Returns {ok: true, value} or {ok: false, message}. */
export function validateFlightDate(raw) {
  const text = String(raw === null || raw === undefined ? "" : raw).trim();
  if (text.length === 0) return { ok: false, message: FLIGHT_DATE_MESSAGES.empty };
  const match = ISO_DATE_PATTERN.exec(text);
  if (!match) return { ok: false, message: FLIGHT_DATE_MESSAGES.invalid };
  const [year, month, day] = [Number(match[1]), Number(match[2]), Number(match[3])];
  const moment = new Date(Date.UTC(year, month - 1, day));
  const real =
    moment.getUTCFullYear() === year && moment.getUTCMonth() === month - 1 && moment.getUTCDate() === day;
  if (!real || year < MIN_FLIGHT_YEAR || year > MAX_FLIGHT_YEAR) {
    return { ok: false, message: FLIGHT_DATE_MESSAGES.invalid };
  }
  return { ok: true, value: text };
}

/**
 * Validates the whole form. Returns {ok: true, payload: {flight_number, cedula, flight_date}}
 * or {ok: false, errors: {flight_number?, cedula?, flight_date?}} with one message per field.
 */
export function validateLostBag(rawNumber, rawPassport, rawDate) {
  const number = validateFlightNumber(rawNumber);
  const cedula = validateCedula(rawPassport);
  const date = validateFlightDate(rawDate);
  if (number.ok && cedula.ok && date.ok) {
    return { ok: true, payload: { flight_number: number.value, cedula: cedula.value, flight_date: date.value } };
  }
  const errors = {};
  if (!number.ok) errors.flight_number = number.message;
  if (!cedula.ok) errors.cedula = cedula.message;
  if (!date.ok) errors.flight_date = date.message;
  return { ok: false, errors };
}

function fieldMessages(detail) {
  const fields = {};
  if (!Array.isArray(detail)) return fields;
  for (const item of detail) {
    const name = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
    if (name === "flight_number") fields.flight_number = FLIGHT_NUMBER_MESSAGES.invalid;
    else if (name === "flight_date") fields.flight_date = FLIGHT_DATE_MESSAGES.invalid;
    else if (name === "cedula") fields.cedula = CEDULA_MESSAGES.invalid;
  }
  return fields;
}

/**
 * Maps a failed POST /tracking/lookup-by-flight to what the form shows.
 * Returns {kind, message, fields, retryAfter, clearCedula}. Kinds: notfound, locked,
 * validation, network, server. The 404 is deliberately uniform (BR-11): it never says
 * which of the three data was wrong.
 */
export function describeFlightLookupError(err) {
  const status = err && typeof err.status === "number" ? err.status : -1;
  const base = { fields: {}, retryAfter: null, clearCedula: false };
  if (status === 0) return { ...base, kind: "network", message: NETWORK_MESSAGE };
  if (status === 404) {
    return { ...base, kind: "notfound", message: NOT_FOUND_FLIGHT_MESSAGE, clearCedula: true };
  }
  if (status === 429) {
    const retryAfter = typeof err.retryAfter === "number" ? err.retryAfter : null;
    return { ...base, kind: "locked", message: lockoutMessage(retryAfter), retryAfter, clearCedula: true };
  }
  if (status === 422) {
    const fields = fieldMessages(err.detail);
    const message = Object.keys(fields).length ? "Revisa los datos marcados." : "Revisa los datos e inténtalo de nuevo.";
    return { ...base, kind: "validation", message, fields };
  }
  return { ...base, kind: "server", message: status >= 500 ? SERVER_MESSAGE : NETWORK_MESSAGE };
}

/** "Encontramos 2 maletas registradas a tu nombre" (singular and zero handled). */
export function foundBagsText(count) {
  const total = Number.isInteger(count) && count > 0 ? count : 0;
  if (total === 0) return "No encontramos maletas registradas a tu nombre en este vuelo";
  if (total === 1) return "Encontramos 1 maleta registrada a tu nombre";
  return `Encontramos ${total} maletas registradas a tu nombre`;
}

export const CLAIM_TYPE_ORDER = ["retrasada", "extraviada", "danada"];

/**
 * Per-bag claim choice (visual aid only; the server decides, BR-05, BR-06).
 * Returns {state: "open", claimId} | {state: "unavailable", reason}
 * | {state: "available", options: [{type, enabled}], defaultType, label}.
 * Every claim type is listed; only the ones BR-05 allows for the bag status are enabled.
 */
export function claimChoices(bagStatus, openClaimId) {
  const offer = claimEligibility(bagStatus, openClaimId);
  if (offer.state === "open") return { state: "open", claimId: offer.claimId };
  if (offer.state === "unavailable") return { state: "unavailable", reason: offer.reason };
  return {
    state: "available",
    options: CLAIM_TYPE_ORDER.map((type) => ({ type, enabled: offer.types.includes(type) })),
    defaultType: offer.types[0],
    label: offer.label,
  };
}

export const LOST_BAG_PATH = "/lost-bag";
export const LOST_BAG_ORIGIN = "lost-bag";

/** Claim form of the existing flow with the bag and type preselected (ids, no personal data). */
export function claimNewPath(bagId, type) {
  return `/track/claims/new?bag_id=${encodeURIComponent(bagId)}&type=${encodeURIComponent(type)}&from=${LOST_BAG_ORIGIN}`;
}

export function claimViewPath(claimId) {
  return `/track/claims/view?id=${encodeURIComponent(claimId)}`;
}

/**
 * Reads the preselection the lost-bag page puts in the claim form URL.
 * `allowedTypes` are the types BR-05 allows for the bag; anything else is ignored.
 * Returns {type: string | null, fromLostBag: boolean}.
 */
export function parseClaimPreselect(typeParam, fromParam, allowedTypes) {
  const type = allowedTypes.includes(typeParam) ? typeParam : null;
  return { type, fromLostBag: fromParam === LOST_BAG_ORIGIN };
}
