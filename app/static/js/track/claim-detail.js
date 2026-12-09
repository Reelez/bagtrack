// /track/claims/view?id=: one claim with its progress and the airline's answer (ux-flows 5.6).
import { apiGet } from "../api.js";
import { CLAIM_STATUS, CLAIM_STATUS_HELP, CLAIM_TYPE, badge, formatDateTime, labelOf, tagLink } from "../labels.js";
import { createStates, getIdParam, h, link } from "../ui.js";
import { startTrackPage } from "./page.js";

if (startTrackPage()) {
  const claimId = getIdParam("id");
  const states = createStates(document.getElementById("view"), {
    notFoundMessage: "No encontramos lo que buscas.",
    backHref: "/track/claims",
    backLabel: "Volver a mis reclamos",
  });

  /** The API keeps no event log for claims (B3): progress comes from its own dates. */
  function renderProgress(claim) {
    const steps = [
      h(
        "li",
        { class: "history-item" },
        h("p", { class: "history-date", text: formatDateTime(claim.created_at) }),
        h("p", { class: "history-line" }, h("span", { class: "history-place", text: "Reclamo presentado" })),
      ),
    ];
    const closed = claim.status === "resuelto" || claim.status === "rechazado";
    steps.push(
      h(
        "li",
        { class: "history-item" },
        h("p", { class: "history-date", text: closed && claim.resolved_at ? formatDateTime(claim.resolved_at) : "Estado actual" }),
        h(
          "p",
          { class: "history-line" },
          h("span", { class: "history-place", text: closed ? "Reclamo cerrado" : "En proceso" }),
          badge(CLAIM_STATUS, claim.status),
        ),
        h("p", { class: "history-note", text: CLAIM_STATUS_HELP[claim.status] || "" }),
      ),
    );
    return h("ol", { class: "history" }, steps);
  }

  async function load() {
    if (claimId === null) {
      states.show("notfound");
      return;
    }
    states.show("loading");
    try {
      const { data: claim } = await apiGet(`/tracking/claims/${claimId}`);
      const closed = claim.status === "resuelto" || claim.status === "rechazado";
      states.content.replaceChildren(
        h(
          "div",
          { class: "detail-header" },
          h("h2", { text: `Reclamo N° ${claim.id}` }),
          badge(CLAIM_STATUS, claim.status),
        ),
        h(
          "dl",
          { class: "detail-list" },
          h("dt", { text: "Maleta" }),
          h("dd", {}, tagLink(`/track/bag?id=${encodeURIComponent(claim.bag_id)}`, claim.bag_tag_code)),
          h("dt", { text: "Tipo" }),
          h("dd", { text: labelOf(CLAIM_TYPE, claim.type) }),
          h("dt", { text: "Presentado" }),
          h("dd", { text: formatDateTime(claim.created_at) }),
          h("dt", { text: "Lo que nos contaste" }),
          h("dd", { class: "preserve", text: claim.description }),
          h("dt", { text: "Respuesta de la aerolínea" }),
          h("dd", {
            class: "preserve",
            text: claim.resolution_note || (closed ? "Sin comentario." : "Estamos revisando tu caso."),
          }),
          claim.resolved_at ? h("dt", { text: "Cerrado" }) : null,
          claim.resolved_at ? h("dd", { text: formatDateTime(claim.resolved_at) }) : null,
        ),
        h("h2", { text: "Progreso" }),
        renderProgress(claim),
        h("p", { class: "actions" }, link(`/track/bag?id=${encodeURIComponent(claim.bag_id)}`, "Ver la ruta de la maleta")),
      );
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  load();
}
