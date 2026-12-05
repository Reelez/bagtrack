// Spanish labels and badge classes for every API enumeration, plus date formatting.
import { h } from "./ui.js";

export const BAG_STATUS = {
  registrado: { label: "Registrado", cssClass: "badge-neutral" },
  en_transito: { label: "En tránsito", cssClass: "badge-info" },
  retrasado: { label: "Retrasado", cssClass: "badge-warning" },
  llegado: { label: "Llegado", cssClass: "badge-success" },
  entregado: { label: "Entregado", cssClass: "badge-done" },
  extraviado: { label: "Extraviado", cssClass: "badge-danger" },
};

export const CLAIM_STATUS = {
  abierto: { label: "Abierto", cssClass: "badge-warning" },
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

export function overdueBadge() {
  return h("span", { class: "badge badge-danger", text: "Atrasado (!)" });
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

export function flightText(flight) {
  return `${flight.number} (${flight.origin} a ${flight.destination})`;
}
