import { apiGet, buildQuery } from "../api.js";
import { CLAIM_STATUS, CLAIM_TYPE, badge, formatDate, labelOf, tagCode } from "../labels.js";
import { startPage } from "../layout.js";
import { createPager, createStates, fillSelect, link, renderTable } from "../ui.js";

const LIMIT = 50;

if (startPage(["passenger"])) {
  const form = document.getElementById("filter-form");
  const statusSelect = document.getElementById("status");
  const typeSelect = document.getElementById("type");
  fillSelect(statusSelect, CLAIM_STATUS, "Todos");
  fillSelect(typeSelect, CLAIM_TYPE, "Todos");

  const states = createStates(document.getElementById("view"), { emptyMessage: "No has presentado reclamos.", emptyImage: "claims" });
  const pager = createPager(LIMIT, () => load());

  async function load() {
    states.show("loading");
    try {
      const query = buildQuery({
        status: statusSelect.value,
        type: typeSelect.value,
        limit: LIMIT,
        offset: pager.offset,
      });
      const { data } = await apiGet(`/claims${query}`);
      if (data.length === 0 && pager.offset === 0) {
        states.show("empty");
        return;
      }
      states.content.replaceChildren(
        renderTable(
          "Mis reclamos",
          [
            { header: "N°", cell: (claim) => link(`/passenger/claims/view?id=${claim.id}`, String(claim.id)) },
            { header: "Maleta", cell: (claim) => tagCode(claim.bag_tag_code) },
            { header: "Tipo", cell: (claim) => labelOf(CLAIM_TYPE, claim.type) },
            { header: "Estado", cell: (claim) => badge(CLAIM_STATUS, claim.status) },
            { header: "Presentado", cell: (claim) => formatDate(claim.created_at) },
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
