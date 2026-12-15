// Business rules mirrored from the API as visual aids only. The server is the
// authority and always validates again (BR-03, BR-05, BR-06, ADR-0006).

export const BAG_TRANSITIONS = {
  registrado: ["en_transito"],
  en_transito: ["llegado", "retrasado", "extraviado"],
  retrasado: ["llegado", "extraviado"],
  llegado: ["entregado"],
  extraviado: ["llegado"],
  entregado: [],
};

export const CLAIM_TRANSITIONS = {
  abierto: ["en_revision", "resuelto", "rechazado"],
  en_revision: ["resuelto", "rechazado"],
  resuelto: [],
  rechazado: [],
};

export const OPEN_CLAIM_STATUSES = ["abierto", "en_revision"];
export const CLOSING_CLAIM_STATUSES = ["resuelto", "rechazado"];

export const TAG_CODE_PATTERN = /^BT-[0-9]{6}$/;
export const MAX_PASSWORD_BYTES = 72;

/** Claim types offered for a bag status (BR-05); empty when not eligible. */
export function claimTypesForBag(bagStatus) {
  switch (bagStatus) {
    case "retrasado":
      return ["retrasada"];
    case "extraviado":
      return ["extraviada"];
    case "llegado":
    case "entregado":
      return ["danada"];
    default:
      return [];
  }
}

/**
 * What the passenger is offered on the bag screen (ux-flows 5.3). Visual aid only:
 * the server decides (BR-05, BR-06).
 * Returns {kind: "open", claimId} | {kind: "claim" | "damage" | "wait"}.
 */
export function claimOffer(bagStatus, openClaimId) {
  if (openClaimId !== null && openClaimId !== undefined) return { kind: "open", claimId: openClaimId };
  if (bagStatus === "retrasado" || bagStatus === "extraviado") return { kind: "claim" };
  if (bagStatus === "llegado" || bagStatus === "entregado") return { kind: "damage" };
  return { kind: "wait" };
}

export const CLAIM_UNAVAILABLE_REASON =
  "Disponible cuando la maleta se reporte como retrasada o extraviada, o si llega dañada.";

/**
 * Per-bag claim action (visual aid only; the server decides, BR-05, BR-06).
 * Returns {state: "open", claimId} | {state: "available", label, types}
 * | {state: "unavailable", reason}.
 */
export function claimEligibility(bagStatus, openClaimId) {
  if (openClaimId !== null && openClaimId !== undefined) return { state: "open", claimId: openClaimId };
  const types = claimTypesForBag(bagStatus);
  if (types.length === 0) return { state: "unavailable", reason: CLAIM_UNAVAILABLE_REASON };
  const label = bagStatus === "retrasado" || bagStatus === "extraviado" ? "Presentar reclamo" : "Reportar daño";
  return { state: "available", label, types };
}

export function nextBagStatuses(status) {
  return BAG_TRANSITIONS[status] || [];
}

export function nextClaimStatuses(status) {
  return CLAIM_TRANSITIONS[status] || [];
}

export function isValidEmail(value) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

export function byteLength(value) {
  return new TextEncoder().encode(value).length;
}

/** Comment is required, and not blank, to close a claim (BR-07). */
export function commentRequiredFor(claimStatus) {
  return CLOSING_CLAIM_STATUSES.includes(claimStatus);
}
