// Spanish labels and badge classes for every API enumeration, plus date formatting.
import { h } from "./ui.js";

export const BAG_STATUS = {
  registrado: { label: "Registrado", cssClass: "badge-neutral" },
  en_transito: { label: "En tránsito", cssClass: "badge-info" },
  retrasado: { label: "Retrasado", cssClass: "badge-warning badge-live" },
  llegado: { label: "Llegado", cssClass: "badge-success" },
  entregado: { label: "Entregado", cssClass: "badge-done" },
  extraviado: { label: "Extraviado", cssClass: "badge-danger badge-live" },
};

// Plain-language explanation of each bag status for the passenger.
export const BAG_STATUS_HELP = {
  registrado: "Tu maleta quedó registrada en el mostrador y está lista para salir.",
  en_transito: "Tu maleta va en camino a su destino.",
  retrasado: "Tu maleta no llegó con tu vuelo. Sigue en proceso y puedes presentar un reclamo.",
  llegado: "Tu maleta llegó a su destino.",
  entregado: "Tu maleta ya fue entregada.",
  extraviado: "Todavía no ubicamos tu maleta. Presenta un reclamo para que el personal la busque.",
};

export const CLAIM_STATUS_HELP = {
  abierto: "Recibimos tu reclamo. Pronto lo revisará el personal.",
  en_revision: "Estamos revisando tu caso.",
  resuelto: "Tu reclamo fue resuelto.",
  rechazado: "Tu reclamo fue cerrado sin resolverse a tu favor. Lee la respuesta de la aerolínea.",
};

export const CLAIM_STATUS = {
  abierto: { label: "Abierto", cssClass: "badge-warning badge-live" },
  en_revision: { label: "En revisión", cssClass: "badge-info" },
  resuelto: { label: "Resuelto", cssClass: "badge-success" },
  rechazado: { label: "Rechazado", cssClass: "badge-danger" },
};

export const CLAIM_TYPE = {
  retrasada: { label: "Retrasada", cssClass: "" },
  extraviada: { label: "Extraviada", cssClass: "" },
  danada: { label: "Dañada", cssClass: "" },
};

export function labelOf(map, value) {
  return map[value] ? map[value].label : String(value);
}

/** Status badge: the text is always present, colour is never the only signal. */
export function badge(map, value) {
  const entry = map[value] || { label: String(value), cssClass: "badge-neutral" };
  return h("span", { class: `badge ${entry.cssClass}`.trim(), text: entry.label });
}

/** Luggage tag chip: the product's signature for bag tag codes (BT-000000). */
export function tagCode(code) {
  return h("span", { class: "tag-code", text: String(code) });
}

/** Luggage tag chip that links to the bag detail. */
export function tagLink(href, code) {
  return h("a", { class: "tag-code", href: href, text: String(code) });
}

/** One stop of a bag's history: date, status badge, place and optional note. */
export function historyItem(event) {
  return h(
    "li",
    { class: "history-item" },
    h("p", { class: "history-date", text: formatDateTime(event.created_at) }),
    h("p", { class: "history-line" }, badge(BAG_STATUS, event.status), h("span", { class: "history-place", text: event.location })),
    event.note ? h("p", { class: "history-note", text: event.note }) : null,
  );
}

export function overdueBadge() {
  return h("span", { class: "badge badge-danger badge-live", text: "Atrasado (!)" });
}

/** The API returns ISO 8601 UTC; values without a zone suffix are treated as UTC. */
export function parseApiDate(value) {
  if (!value) return null;
  const text = String(value);
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(text);
  const date = new Date(hasZone ? text : `${text}Z`);
  return Number.isNaN(date.getTime()) ? null : date;
}

const DATE_TIME = new Intl.DateTimeFormat("es-PA", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

const DATE_ONLY = new Intl.DateTimeFormat("es-PA", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

export function formatDateTime(value) {
  const date = parseApiDate(value);
  return date ? DATE_TIME.format(date) : "";
}

export function formatDate(value) {
  const date = parseApiDate(value);
  return date ? DATE_ONLY.format(date) : "";
}

/** "PTY → MIA" */
export function routeText(flight) {
  return `${flight.origin} → ${flight.destination}`;
}

export function flightText(flight) {
  return `${flight.number} (${flight.origin} a ${flight.destination})`;
}
