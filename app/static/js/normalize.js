// Normalization and validation of the two lookup fields (ADR-0009, api.md 1.4).
// This mirrors app/core/tickets.py as a convenience for the user: the server is
// authoritative and validates again. Pure functions, free of browser globals.

// Whitespace, the ASCII hyphen, the Unicode dashes and the minus sign.
const SEPARATORS = /[\s\-\u2010-\u2015\u2212]+/g;
const TICKET_CODE_PATTERN = /^[A-HJ-NP-Z2-9]{6}$/;
// The identity field accepts any ID document (cedula or passport); `cedula` is only
// the internal name kept for API compatibility (ADR-0009).
const CEDULA_PATTERN = /^[A-Z0-9]{4,20}$/;
const LOOK_ALIKE = /[O0I1]/;

export const TICKET_CODE_LENGTH = 6;
export const MAX_TICKET_CODE_INPUT = 20;
export const MAX_CEDULA_INPUT = 40;

export const TICKET_CODE_MESSAGES = {
  empty: "Escribe el código de compra.",
  length: "El código de compra tiene 6 letras y números, por ejemplo Q4K7MZ.",
  lookAlike:
    "El código no usa la letra O ni el número 0, ni la letra I ni el número 1. Revisa esos caracteres.",
};

export const CEDULA_MESSAGES = {
  empty: "Escribe tu cédula o tu número de pasaporte.",
  invalid: "Revisa tu cédula o tu número de pasaporte. Debe tener entre 4 y 20 letras o números.",
};

/** NFKC, no spaces or hyphens, upper case. Never throws. */
export function squash(raw) {
  return String(raw === null || raw === undefined ? "" : raw)
    .normalize("NFKC")
    .replace(SEPARATORS, "")
    .toUpperCase();
}

export function normalizeTicketCode(raw) {
  return squash(raw);
}

export function normalizeCedula(raw) {
  return squash(raw);
}

/** Returns {ok: true, value} or {ok: false, message}. */
export function validateTicketCode(raw) {
  const value = normalizeTicketCode(raw);
  if (value.length === 0) return { ok: false, message: TICKET_CODE_MESSAGES.empty };
  if (value.length !== TICKET_CODE_LENGTH) return { ok: false, message: TICKET_CODE_MESSAGES.length };
  if (LOOK_ALIKE.test(value)) return { ok: false, message: TICKET_CODE_MESSAGES.lookAlike };
  if (!TICKET_CODE_PATTERN.test(value)) return { ok: false, message: TICKET_CODE_MESSAGES.length };
  return { ok: true, value };
}

/** Returns {ok: true, value} or {ok: false, message}. */
export function validateCedula(raw) {
  const value = normalizeCedula(raw);
  if (value.length === 0) return { ok: false, message: CEDULA_MESSAGES.empty };
  if (!CEDULA_PATTERN.test(value)) return { ok: false, message: CEDULA_MESSAGES.invalid };
  return { ok: true, value };
}

/**
 * Validates the whole form. Returns {ok: true, payload: {ticket_code, cedula}} or
 * {ok: false, errors: {ticket_code?, cedula?}} with one message per field.
 */
export function validateLookup(rawCode, rawCedula) {
  const code = validateTicketCode(rawCode);
  const cedula = validateCedula(rawCedula);
  if (code.ok && cedula.ok) {
    return { ok: true, payload: { ticket_code: code.value, cedula: cedula.value } };
  }
  const errors = {};
  if (!code.ok) errors.ticket_code = code.message;
  if (!cedula.ok) errors.cedula = cedula.message;
  return { ok: false, errors };
}
