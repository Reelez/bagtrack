// /track/bag?id=: route of one bag with its explanation and claim entry (ux-flows 5.3).
import { apiGet } from "../api.js";
import { BAG_STATUS, BAG_STATUS_HELP, badge, formatDateTime, routeText, tagCode } from "../labels.js";
import { claimOffer } from "../rules.js";
import { createStates, getIdParam, h } from "../ui.js";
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
    const offer = claimOffer(bag.status, bag.open_claim_id);
    const claimLink = (text) =>
      h("a", { class: "button", href: `/track/claims/new?bag_id=${encodeURIComponent(bag.id)}`, text });
    const box = h("section", { class: "callout", "aria-labelledby": "claim-heading" });
    box.append(h("h2", { id: "claim-heading", text: "Reclamos" }));
    if (offer.kind === "open") {
      box.append(
        h("p", { text: "Ya tienes un reclamo abierto para esta maleta." }),
        h("a", {
          class: "button",
          href: `/track/claims/view?id=${encodeURIComponent(offer.claimId)}`,
          text: `Ver mi reclamo N° ${offer.claimId}`,
        }),
      );
    } else if (offer.kind === "claim") {
      box.append(
        h("p", { text: bag.status === "retrasado" ? "Tu maleta está retrasada." : "Tu maleta está extraviada." }),
        claimLink("Presentar un reclamo"),
      );
    } else if (offer.kind === "damage") {
      box.append(h("p", { text: "¿Tu maleta llegó dañada?" }), claimLink("Reportar daño"));
    } else {
      box.append(
        h("p", { text: "Si tu maleta se retrasa o se pierde, podrás presentar un reclamo desde aquí." }),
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
