import { apiGet } from "../api.js";
import { CLAIM_STATUS, CLAIM_TYPE, badge, formatDateTime, labelOf, tagLink } from "../labels.js";
import { startPage } from "../layout.js";
import { createStates, getIdParam, h } from "../ui.js";

if (startPage(["passenger"])) {
  const claimId = getIdParam("id");
  const states = createStates(document.getElementById("view"), {
    backHref: "/passenger/claims",
    backLabel: "Volver a mis reclamos",
  });

  async function load() {
    if (claimId === null) {
      states.show("notfound");
      return;
    }
    states.show("loading");
    try {
      const { data: claim } = await apiGet(`/claims/${claimId}`);
      const finished = Boolean(claim.resolution_note || claim.resolved_at);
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
          h("dd", {}, tagLink(`/passenger/bags/view?id=${claim.bag_id}`, claim.bag_tag_code)),
          h("dt", { text: "Tipo" }),
          h("dd", { text: labelOf(CLAIM_TYPE, claim.type) }),
          h("dt", { text: "Presentado" }),
          h("dd", { text: formatDateTime(claim.created_at) }),
          h("dt", { text: "Descripción" }),
          h("dd", { class: "preserve", text: claim.description }),
          h("dt", { text: "Respuesta del personal" }),
          h("dd", {
            class: "preserve",
            text: claim.resolution_note || (finished ? "Sin comentario." : "Aún no hay respuesta."),
          }),
          claim.resolved_at ? h("dt", { text: "Cerrado" }) : null,
          claim.resolved_at ? h("dd", { text: formatDateTime(claim.resolved_at) }) : null,
        ),
      );
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  load();
}
