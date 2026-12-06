import { apiGet, buildQuery } from "../api.js";
import { BAG_STATUS, badge, flightText, tagLink } from "../labels.js";
import { startPage } from "../layout.js";
import { createPager, createStates, fillSelect, renderTable } from "../ui.js";

const LIMIT = 50;

if (startPage(["passenger"])) {
  const form = document.getElementById("filter-form");
  const statusSelect = document.getElementById("status");
  fillSelect(statusSelect, BAG_STATUS, "Todos");

  const states = createStates(document.getElementById("view"), {
    emptyImage: "bags",
    emptyMessage:
      "No tienes maletas registradas. Si acabas de volar, el personal de la aerolínea registrará tu equipaje.",
  });
  const pager = createPager(LIMIT, () => load());

  async function load() {
    states.show("loading");
    try {
      const query = buildQuery({ status: statusSelect.value, limit: LIMIT, offset: pager.offset });
      const { data } = await apiGet(`/bags${query}`);
      if (data.length === 0 && pager.offset === 0) {
        states.show("empty");
        return;
      }
      states.content.replaceChildren(
        renderTable(
          "Mis maletas",
          [
            { header: "Etiqueta", cell: (bag) => tagLink(`/passenger/bags/view?id=${bag.id}`, bag.tag_code) },
            { header: "Vuelo", cell: (bag) => flightText(bag.flight) },
            { header: "Descripción", cell: (bag) => bag.description },
            { header: "Estado", cell: (bag) => badge(BAG_STATUS, bag.status) },
          ],
          data,
        ),
        pager.node,
      );
      pager.update(data.length);
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    pager.reset();
    load();
  });
  load();
}
