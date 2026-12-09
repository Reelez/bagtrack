// /track: purchase summary with flight and bags (ux-flows 5.2).
import { apiGet } from "../api.js";
import { BAG_STATUS, BAG_STATUS_HELP, badge, formatDateTime, routeText, tagCode } from "../labels.js";
import { createStates, h } from "../ui.js";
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
        "p",
        { class: "actions" },
        h("a", { class: "button", href: `/track/bag?id=${encodeURIComponent(bag.id)}`, text: "Ver ruta" }),
        bag.open_claim_id !== null && bag.open_claim_id !== undefined
          ? h("a", {
              href: `/track/claims/view?id=${encodeURIComponent(bag.open_claim_id)}`,
              text: `Reclamo abierto N° ${bag.open_claim_id}`,
            })
          : null,
      ),
    );
  }

  async function load() {
    states.show("loading");
    try {
      const [{ data: ticket }, { data: bags }] = await Promise.all([
        apiGet("/tracking/ticket"),
        apiGet("/tracking/bags"),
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
