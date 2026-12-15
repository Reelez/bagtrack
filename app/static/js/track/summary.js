// /track: purchase summary with flight and bags (ux-flows 5.2).
import { apiGet } from "../api.js";
import { BAG_STATUS, BAG_STATUS_HELP, CLAIM_STATUS, CLAIM_TYPE, badge, formatDateTime, labelOf, routeText, tagCode } from "../labels.js";
import { createStates, h, link } from "../ui.js";
import { renderClaimAction } from "./claim-action.js";
import { startTrackPage } from "./page.js";

const EMPTY_TEXT =
  "Tu compra todavía no tiene maletas registradas. Si ya entregaste tu equipaje en el mostrador, vuelve a consultar en unos minutos.";

if (startTrackPage()) {
  const states = createStates(document.getElementById("view"), {
    emptyImage: "bags",
    emptyMessage: EMPTY_TEXT,
    notFoundMessage: "No encontramos lo que buscas.",
  });

  function renderTicket(ticket) {
    return h(
      "section",
      { class: "ticket-card", "aria-labelledby": "greeting" },
      h("h2", { id: "greeting", text: `Hola, ${ticket.passenger_name}` }),
      h(
        "dl",
        { class: "ticket-facts" },
        h("div", {}, h("dt", { text: "Compra" }), h("dd", { class: "mono", text: ticket.ticket_code })),
        h("div", {}, h("dt", { text: "Vuelo" }), h("dd", { text: ticket.flight.number })),
        h("div", {}, h("dt", { text: "Ruta" }), h("dd", { text: routeText(ticket.flight) })),
        h("div", {}, h("dt", { text: "Salida" }), h("dd", { text: formatDateTime(ticket.flight.departure_at) })),
      ),
      h("p", {
        class: "ticket-note",
        text: ticket.email_notifications
          ? "Te avisaremos por correo cuando cambie el estado."
          : "Tu compra no tiene un correo registrado. Vuelve a consultar aquí cuando quieras.",
      }),
    );
  }

  function renderBag(bag) {
    return h(
      "li",
      { class: "bag-card" },
      h("div", { class: "bag-card-head" }, tagCode(bag.tag_code), badge(BAG_STATUS, bag.status)),
      h("p", { class: "bag-card-desc", text: bag.description }),
      h("p", { class: "bag-card-help", text: BAG_STATUS_HELP[bag.status] || "" }),
      h(
        "p",
        { class: "bag-card-where" },
        h("span", { class: "bag-card-label", text: "Última ubicación" }),
        h("strong", { text: bag.current_location || "Aún sin movimientos" }),
        bag.last_update_at ? h("span", { class: "muted", text: `Actualizado: ${formatDateTime(bag.last_update_at)}` }) : null,
      ),
      h(
        "div",
        { class: "bag-card-actions" },
        h("a", { class: "button button-secondary", href: `/track/bag?id=${encodeURIComponent(bag.id)}`, text: "Ver ruta" }),
        renderClaimAction(bag),
      ),
    );
  }

  function renderClaims(claims) {
    const items = claims.map((claim) =>
      h(
        "li",
        { class: "claim-item" },
        h(
          "div",
          { class: "claim-item-head" },
          link(`/track/claims/view?id=${encodeURIComponent(claim.id)}`, `Reclamo N° ${claim.id}`),
          badge(CLAIM_STATUS, claim.status),
        ),
        h("p", { class: "muted", text: `Maleta ${claim.bag_tag_code} \u00b7 ${labelOf(CLAIM_TYPE, claim.type)}` }),
      ),
    );
    return h(
      "section",
      { "aria-labelledby": "claims-heading" },
      h("h2", { id: "claims-heading", text: "Tus reclamos" }),
      claims.length
        ? h("ul", { class: "claim-list" }, items)
        : h("p", { class: "muted", text: "Aún no has presentado reclamos para esta compra." }),
      h("p", {}, link("/track/claims", "Ver todos mis reclamos")),
    );
  }

  async function load() {
    states.show("loading");
    try {
      const [{ data: ticket }, { data: bags }, claims] = await Promise.all([
        apiGet("/tracking/ticket"),
        apiGet("/tracking/bags"),
        // The claims block is secondary: a failure here must not hide the bags.
        apiGet("/tracking/claims").then(({ data }) => data, () => null),
      ]);
      const blocks = [renderTicket(ticket)];
      if (bags.length === 0) {
        blocks.push(
          h(
            "div",
            { class: "empty" },
            h("img", { src: "/static/img/empty-bags.svg", alt: "", width: "220", height: "170", "aria-hidden": "true" }),
            h("p", { text: EMPTY_TEXT }),
          ),
        );
      } else {
        blocks.push(h("h2", { text: bags.length === 1 ? "Tu maleta" : "Tus maletas" }), h("ul", { class: "bag-list" }, bags.map(renderBag)));
      }
      if (claims !== null && bags.length > 0) blocks.push(renderClaims(claims));
      blocks.push(h("p", { class: "muted", text: "Por seguridad, esta consulta se cierra sola a los 30 minutos." }));
      states.content.replaceChildren(...blocks);
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  load();
}
