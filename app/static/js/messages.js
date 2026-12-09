// Plain-language messages for API errors of the public portal. Pure functions,
// free of browser globals, so they can be unit tested.
import { CEDULA_MESSAGES, TICKET_CODE_MESSAGES } from "./normalize.js";

export const NETWORK_MESSAGE = "No se pudo conectar con el servidor. Intenta de nuevo.";
export const NOT_FOUND_LOOKUP_MESSAGE =
  "No encontramos una compra con ese ID de compra y ese número de pasaporte. Revisa los datos e inténtalo de nuevo.";
export const EXPIRED_MESSAGE =
  "Tu consulta expiró. Por seguridad se cierra a los 30 minutos: vuelve a ingresar tus datos.";
export const ENDED_MESSAGE = "Consulta terminada. Tus datos ya no están en este navegador.";
export const SERVER_MESSAGE =
  "No pudimos completar la consulta en este momento. Inténtalo de nuevo en unos minutos.";

/** Whole minutes to wait, rounded up and never less than one. */
export function retryMinutes(seconds) {
  const value = Number(seconds);
  if (!Number.isFinite(value) || value <= 0) return 1;
  return Math.max(1, Math.ceil(value / 60));
}

/** "Hiciste varios intentos seguidos. Por seguridad, espera 15 minutos e inténtalo de nuevo." */
export function lockoutMessage(seconds) {
  if (seconds === null || seconds === undefined) {
    return "Hiciste varios intentos seguidos. Por seguridad, espera unos minutos e inténtalo de nuevo.";
  }
  const minutes = retryMinutes(seconds);
  const unit = minutes === 1 ? "minuto" : "minutos";
  return `Hiciste varios intentos seguidos. Por seguridad, espera ${minutes} ${unit} e inténtalo de nuevo.`;
}

/** "14:32" from a number of seconds; negative values count as zero. */
export function formatCountdown(seconds) {
  const total = Math.max(0, Math.ceil(Number(seconds) || 0));
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return `${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
}

/** Seconds left until `deadlineMs` (epoch milliseconds), rounded up, never negative. */
export function secondsLeft(deadlineMs, nowMs) {
  return Math.max(0, Math.ceil((deadlineMs - nowMs) / 1000));
}

function fieldMessages(detail) {
  const fields = {};
  if (!Array.isArray(detail)) return fields;
  for (const item of detail) {
    const name = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
    if (name === "ticket_code") fields.ticket_code = TICKET_CODE_MESSAGES.length;
    else if (name === "cedula") fields.cedula = CEDULA_MESSAGES.invalid;
  }
  return fields;
}

/**
 * Maps a failed POST /tracking/lookup to what the form shows.
 * Returns {kind, message, fields, retryAfter, clearCedula}. Kinds: notfound,
 * locked, validation, network, server. The 404 is deliberately uniform (BR-11).
 */
export function describeLookupError(err) {
  const status = err && typeof err.status === "number" ? err.status : -1;
  const base = { fields: {}, retryAfter: null, clearCedula: false };
  if (status === 0) return { ...base, kind: "network", message: NETWORK_MESSAGE };
  if (status === 404) {
    return { ...base, kind: "notfound", message: NOT_FOUND_LOOKUP_MESSAGE, clearCedula: true };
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

/** Message for a failed POST /tracking/claims (api.md 3.3, ux-flows 5.4). */
export function claimErrorMessage(err) {
  const status = err && typeof err.status === "number" ? err.status : -1;
  if (status === 0) return NETWORK_MESSAGE;
  if (status === 409) return "Ya tienes un reclamo abierto para esta maleta.";
  if (status === 422 && typeof err.detail === "string") {
    return "Por ahora no se puede presentar este tipo de reclamo para esta maleta.";
  }
  if (status === 422) return "Revisa los datos del reclamo.";
  return "No pudimos enviar tu reclamo. Inténtalo de nuevo.";
}
