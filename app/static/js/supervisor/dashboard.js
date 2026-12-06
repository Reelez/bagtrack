import { apiGet } from "../api.js";
import { BAG_STATUS, CLAIM_STATUS, CLAIM_TYPE, badge, formatDateTime, labelOf } from "../labels.js";
import { startPage } from "../layout.js";
import { clear, createStates, h, link, renderTable } from "../ui.js";

// Agents may open the route and receive the API 403 as an explicit message;
// passengers are redirected to their own home. The API is the real barrier.
if (startPage(["agent", "supervisor"])) {
  const states = createStates(document.getElementById("view"));

  const refresh = h("button", { type: "button", class: "button button-secondary", text: "Actualizar" });
  const updated = h("p", { class: "muted", id: "updated-at", role: "status" });
  const toolbar = h("div", { class: "actions" }, refresh, updated);
  document.getElementById("view").before(toolbar);

  function card(title, value, alert) {
    return h(
      "section",
      { class: alert ? "card card-alert" : "card" },
      h("h2", { text: title }),
      h("p", { class: "card-value", text: String(value) }),
    );
  }

  /** Distribution as a table; a <progress> shows the share without relying on colour. */
  function distribution(caption, map, labels, total) {
    const rows = Object.keys(labels).map((key) => ({ key, count: map[key] || 0 }));
    return renderTable(
      caption,
      [
        { header: "Estado", cell: (row) => labelOf(labels, row.key) },
        { header: "Cantidad", cell: (row) => String(row.count) },
        {
          header: "Proporción",
          cell: (row) =>
            h("progress", {
              max: String(total || 1),
              value: String(row.count),
              "aria-label": `${labelOf(labels, row.key)}: ${row.count} de ${total}`,
            }),
        },
      ],
      rows,
    );
  }

  function render(data) {
    const totalBags = Object.values(data.bags_by_status).reduce((sum, n) => sum + n, 0);
    const totalClaims = Object.values(data.claims_by_status).reduce((sum, n) => sum + n, 0);
    const overdue = data.overdue_claims;
    const overdueNode =
      overdue.items.length === 0
        ? h("p", { class: "empty", text: "No hay reclamos atrasados." })
        : renderTable(
            "Reclamos atrasados (más de 48 horas sin resolver)",
            [
              { header: "N°", cell: (item) => link(`/staff/claims/view?id=${item.id}`, String(item.id)) },
              { header: "Maleta", cell: (item) => item.bag_tag_code },
              { header: "Tipo", cell: (item) => labelOf(CLAIM_TYPE, item.type) },
              { header: "Estado", cell: (item) => badge(CLAIM_STATUS, item.status) },
              { header: "Horas abierto", cell: (item) => String(item.hours_open) },
            ],
            overdue.items,
          );

    clear(states.content).append(
      h(
        "div",
        { class: "cards" },
        card("Reclamos abiertos", data.open_claims, false),
        card(overdue.count > 0 ? "Reclamos atrasados (!)" : "Reclamos atrasados", overdue.count, overdue.count > 0),
        card("Total de maletas", totalBags, false),
      ),
      h(
        "div",
        { class: "two-columns" },
        h("div", {}, h("h2", { text: "Maletas por estado" }), distribution("Maletas por estado", data.bags_by_status, BAG_STATUS, totalBags)),
        h("div", {}, h("h2", { text: "Reclamos por estado" }), distribution("Reclamos por estado", data.claims_by_status, CLAIM_STATUS, totalClaims)),
      ),
      h("h2", { text: "Reclamos atrasados" }),
      overdueNode,
      h(
        "p",
        { class: "actions" },
        h("a", { class: "button button-secondary", href: "/staff/claims", text: "Ver todos los reclamos" }),
        h("a", { class: "button button-secondary", href: "/staff/bags", text: "Ver maletas" }),
      ),
    );
    updated.textContent = `Actualizado: ${formatDateTime(data.generated_at)}`;
  }

  async function load() {
    refresh.disabled = true;
    toolbar.hidden = false;
    states.show("loading");
    try {
      const { data } = await apiGet("/dashboard");
      render(data);
      states.show("content");
    } catch (err) {
      // Without permission a refresh can never succeed: do not offer it.
      if (err && err.status === 403) toolbar.hidden = true;
      states.fail(err);
    } finally {
      refresh.disabled = false;
    }
  }

  states.onRetry(load);
  refresh.addEventListener("click", load);
  load();
}
