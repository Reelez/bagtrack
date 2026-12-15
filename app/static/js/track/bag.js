// /track/bag?id=: route of one bag with its explanation and claim entry (ux-flows 5.3).
import { apiGet } from "../api.js";
import { BAG_STATUS, BAG_STATUS_HELP, badge, formatDateTime, routeText, tagCode } from "../labels.js";
import { createStates, getIdParam, h } from "../ui.js";
import { renderClaimAction } from "./claim-action.js";
import { startTrackPage } from "./page.js";

if (startTrackPage()) {
  const bagId = getIdParam("id");
  const states = createStates(document.getElementById("view"), {
    notFoundMessage: "No encontramos lo que buscas.",
    backHref: "/track",
    backLabel: "Volver a mi equipaje",
  });

  /** One stop of the route: place first, then status, date and the optional note. */
  function renderStop(event, isLast) {
    return h(
      "li",
      { class: isLast ? "history-item is-current" : "history-item" },
      h("p", { class: "history-date", text: formatDateTime(event.created_at) }),
      h(
        "p",
        { class: "history-line" },
        h("span", { class: "history-place", text: event.location }),
        badge(BAG_STATUS, event.status),
        isLast ? h("span", { class: "current-mark", text: "Ubicación actual" }) : null,
      ),
      event.note ? h("p", { class: "history-note", text: event.note }) : null,
    );
  }

  function renderClaimBox(bag) {
    const intro = {
      retrasado: "Tu maleta está retrasada. Puedes presentar un reclamo y te avisaremos de cada avance.",
      extraviado: "Tu maleta está extraviada. Puedes presentar un reclamo y te avisaremos de cada avance.",
      llegado: "¿Tu maleta llegó dañada? Puedes reportar el daño desde aquí.",
      entregado: "¿Tu maleta llegó dañada? Puedes reportar el daño desde aquí.",
    }[bag.status];
    const box = h("section", { class: "callout", "aria-labelledby": "claim-heading" });
    box.append(
      h("h2", { id: "claim-heading", text: "Reclamos" }),
      intro ? h("p", { text: intro }) : null,
      renderClaimAction(bag),
      h("p", {}, h("a", { href: "/track/claims", text: "Ver todos mis reclamos" })),
    );
    return box;
  }

  async function load() {
    if (bagId === null) {
      states.show("notfound");
      return;
    }
    states.show("loading");
    try {
      const { data: bag } = await apiGet(`/tracking/bags/${bagId}`);
      const events = bag.events || [];
      states.content.replaceChildren(
        h(
          "div",
          { class: "detail-header" },
          h("h2", {}, "Maleta ", tagCode(bag.tag_code)),
          badge(BAG_STATUS, bag.status),
        ),
        h("p", { class: "status-help", text: BAG_STATUS_HELP[bag.status] || "" }),
        h(
          "dl",
          { class: "detail-list" },
          h("dt", { text: "Vuelo" }),
          h("dd", { text: `${bag.flight.number}. ${routeText(bag.flight)}. Salida: ${formatDateTime(bag.flight.departure_at)}` }),
          h("dt", { text: "Descripción" }),
          h("dd", { text: bag.description }),
          h("dt", { text: "Peso" }),
          h("dd", { text: bag.weight_kg === null ? "No registrado" : `${bag.weight_kg} kg` }),
          h("dt", { text: "Ubicación actual" }),
          h("dd", { text: bag.current_location || "Aún sin movimientos" }),
        ),
        h("h2", { text: "Ruta de tu maleta" }),
        events.length
          ? h("ol", { class: "history" }, events.map((event, index) => renderStop(event, index === events.length - 1)))
          : h("p", { class: "muted", text: "Aún no hay movimientos registrados para esta maleta." }),
        renderClaimBox(bag),
      );
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  load();
}
