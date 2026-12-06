import { apiGet, buildQuery } from "../api.js";
import { BAG_STATUS, badge, flightText, tagLink } from "../labels.js";
import { startPage } from "../layout.js";
import { TAG_CODE_PATTERN } from "../rules.js";
import {
  clearFieldErrors,
  createPager,
  createStates,
  fillSelect,
  focusFirstInvalid,
  renderTable,
  setFieldError,
} from "../ui.js";

const LIMIT = 50;

if (startPage(["agent", "supervisor"])) {
  const form = document.getElementById("filter-form");
  const tagInput = document.getElementById("tag_code");
  const statusSelect = document.getElementById("status");
  fillSelect(statusSelect, BAG_STATUS, "Todos");

  const states = createStates(document.getElementById("view"), {
    emptyMessage: "No hay maletas con esos filtros.",
    emptyImage: "bags",
  });
  const pager = createPager(LIMIT, () => load());

  async function load() {
    states.show("loading");
    try {
      const query = buildQuery({
        tag_code: tagInput.value.trim(),
        status: statusSelect.value,
        limit: LIMIT,
        offset: pager.offset,
      });
      const { data } = await apiGet(`/bags${query}`);
      if (data.length === 0 && pager.offset === 0) {
        states.show("empty");
        return;
      }
      states.content.replaceChildren(
        renderTable(
          "Maletas",
          [
            { header: "Etiqueta", cell: (bag) => tagLink(`/admin/bags/view?id=${bag.id}`, bag.tag_code) },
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
    clearFieldErrors(form);
    const tag = tagInput.value.trim();
    if (tag && !TAG_CODE_PATTERN.test(tag)) {
      setFieldError(tagInput, "La etiqueta debe tener el formato BT- seguido de 6 dígitos.");
      focusFirstInvalid(form);
      return;
    }
    pager.reset();
    load();
  });
  load();
}
