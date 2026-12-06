import { apiGet } from "../api.js";
import { BAG_STATUS, CLAIM_STATUS, CLAIM_TYPE, badge, formatDateTime, labelOf, tagCode } from "../labels.js";
import { startPage } from "../layout.js";
import { clear, countUp, createStates, h, link, renderTable } from "../ui.js";

// Agents may open the route and receive the API 403 as an explicit message;
// passengers are redirected to their own home. The API is the real barrier.
if (startPage(["agent", "supervisor"])) {
  const states = createStates(document.getElementById("view"));

  const refresh = h("button", { type: "button", class: "button button-secondary", text: "Actualizar" });
  const updated = h("p", { class: "muted", id: "updated-at", role: "status" });
  const toolbar = h("div", { class: "toolbar" }, refresh, updated);
  document.getElementById("view").before(toolbar);

  /** Secondary figure: label and value on one line, optional link underneath. */
  function stat(title, value, action) {
    return h(
      "section",
      { class: "stat" },
      h("h2", { text: title }),
      h("p", { class: "stat-value", text: String(value) }),
      action,
    );
  }

  /** Distribution as a table; a <progress> shows the share without relying on colour. */
  function distribution(title, map, labels, total) {
    const rows = Object.keys(labels).map((key) => ({ key, count: map[key] || 0 }));
    return h(
      "section",
      {},
      h("h2", { text: title }),
      renderTable(
        title,
        [
          { header: "Estado", cell: (row) => badge(labels, row.key) },
          { header: "Cantidad", numeric: true, cell: (row) => String(row.count) },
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
      ),
    );
  }

  /** Focal point of the view: overdue claims, the figure first and the rows right below it. */
  function overduePanel(overdue) {
    const active = overdue.count > 0;
    return h(
      "section",
      { class: active ? "overdue-panel is-active" : "overdue-panel is-clear", "aria-labelledby": "overdue-heading" },
      h(
        "div",
        { class: "overdue-head" },
        h("p", { class: "overdue-count", text: String(overdue.count) }),
        h(
          "div",
          {},
          h("h2", { id: "overdue-heading", text: "Reclamos atrasados" }),
          h("p", { class: "muted", text: "Más de 48 horas sin resolver" }),
        ),
        h("a", { class: "button button-secondary", href: "/admin/claims", text: "Ver todos los reclamos" }),
      ),
      active
        ? renderTable(
            "Reclamos atrasados (más de 48 horas sin resolver)",
            [
              { header: "N°", cell: (item) => link(`/admin/claims/view?id=${item.id}`, String(item.id)) },
              { header: "Maleta", cell: (item) => tagCode(item.bag_tag_code) },
              { header: "Tipo", cell: (item) => labelOf(CLAIM_TYPE, item.type) },
              { header: "Estado", cell: (item) => badge(CLAIM_STATUS, item.status) },
              { header: "Horas abierto", numeric: true, cell: (item) => String(item.hours_open) },
            ],
            overdue.items,
          )
        : h("p", { class: "empty", text: "No hay reclamos atrasados." }),
    );
  }

  function render(data) {
    const totalBags = Object.values(data.bags_by_status).reduce((sum, n) => sum + n, 0);
    const totalClaims = Object.values(data.claims_by_status).reduce((sum, n) => sum + n, 0);

    const panels = clear(states.content);
    panels.append(
      overduePanel(data.overdue_claims),
      h(
        "div",
        { class: "stat-row" },
        stat("Reclamos abiertos", data.open_claims),
        stat("Total de maletas", totalBags, link("/admin/bags", "Ver maletas")),
      ),
      h(
        "div",
        { class: "two-columns" },
        distribution("Maletas por estado", data.bags_by_status, BAG_STATUS, totalBags),
        distribution("Reclamos por estado", data.claims_by_status, CLAIM_STATUS, totalClaims),
      ),
    );
    for (const figure of panels.querySelectorAll(".overdue-count, .stat-value")) countUp(figure, figure.textContent);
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
