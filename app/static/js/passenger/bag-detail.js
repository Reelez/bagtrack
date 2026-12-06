import { apiGet } from "../api.js";
import { BAG_STATUS, badge, flightText, formatDateTime, labelOf } from "../labels.js";
import { startPage } from "../layout.js";
import { claimTypesForBag } from "../rules.js";
import { createStates, getIdParam, h, link } from "../ui.js";
import { findOpenClaim } from "./open-claim.js";

if (startPage(["passenger"])) {
  const bagId = getIdParam("id");
  const states = createStates(document.getElementById("view"), {
    backHref: "/passenger/bags",
    backLabel: "Volver a mis maletas",
  });

  function renderClaimBox(bag, openClaim) {
    const box = h("section", { class: "callout", "aria-labelledby": "claim-heading" });
    box.append(h("h2", { id: "claim-heading", text: "Reclamos" }));
    if (openClaim) {
      box.append(
        h("p", { text: "Ya tienes un reclamo abierto sobre esta maleta." }),
        link(`/passenger/claims/view?id=${openClaim.id}`, "Ver mi reclamo"),
      );
    } else if (claimTypesForBag(bag.status).length > 0) {
      box.append(
        h("p", { text: "Si hay un problema con esta maleta, puedes presentar un reclamo." }),
        h("a", { class: "button", href: `/passenger/claims/new?bag_id=${bag.id}`, text: "Presentar un reclamo" }),
      );
    } else {
      box.append(
        h("p", {
          text: `Aún no puedes presentar un reclamo: la maleta está en estado ${labelOf(BAG_STATUS, bag.status)}.`,
        }),
      );
    }
    return box;
  }

  async function load() {
    if (bagId === null) {
      states.show("notfound");
      return;
    }
    states.show("loading");
    try {
      const [{ data: bag }, { data: events }] = await Promise.all([
        apiGet(`/bags/${bagId}`),
        apiGet(`/bags/${bagId}/events`),
      ]);
      const openClaim = await findOpenClaim(bag.id);
      const history = events.map((event) =>
        h(
          "li",
          {},
          h("span", { class: "history-date", text: formatDateTime(event.created_at) }),
          " ",
          badge(BAG_STATUS, event.status),
          " ",
          h("span", { text: event.location }),
          event.note ? h("span", { class: "muted", text: ` - ${event.note}` }) : null,
        ),
      );
      states.content.replaceChildren(
        h(
          "div",
          { class: "detail-header" },
          h("h2", { text: `Maleta ${bag.tag_code}` }),
          badge(BAG_STATUS, bag.status),
        ),
        h(
          "dl",
          { class: "detail-list" },
          h("dt", { text: "Vuelo" }),
          h("dd", { text: `${flightText(bag.flight)}. Salida: ${formatDateTime(bag.flight.departure_at)}` }),
          h("dt", { text: "Descripción" }),
          h("dd", { text: bag.description }),
          h("dt", { text: "Peso" }),
          h("dd", { text: bag.weight_kg === null ? "No registrado" : `${bag.weight_kg} kg` }),
        ),
        h("h2", { text: "Historial de estados" }),
        history.length
          ? h("ol", { class: "history" }, history)
          : h("p", { class: "empty", text: "Aún no hay movimientos registrados." }),
        renderClaimBox(bag, openClaim),
      );
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  load();
}
