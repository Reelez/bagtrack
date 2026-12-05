import { apiGet, apiPost } from "../api.js";
import { BAG_STATUS, badge, flightText, formatDateTime, labelOf } from "../labels.js";
import { startPage } from "../layout.js";
import { nextBagStatuses } from "../rules.js";
import {
  applyServerErrors,
  attachCounter,
  clearFieldErrors,
  clearMessage,
  createStates,
  field,
  focusFirstInvalid,
  getIdParam,
  h,
  setFieldError,
  setSubmitting,
  showMessage,
} from "../ui.js";

const MAX_LOCATION = 120;
const MAX_NOTE = 500;

if (startPage(["agent", "supervisor"])) {
  const bagId = getIdParam("id");
  const states = createStates(document.getElementById("view"), {
    backHref: "/staff/bags",
    backLabel: "Volver a maletas",
  });

  function buildStatusForm(bag) {
    const options = nextBagStatuses(bag.status);
    if (options.length === 0) {
      return h("p", { class: "empty", text: "Estado final: no admite cambios." });
    }
    const select = h(
      "select",
      { id: "status", name: "status", required: true },
      h("option", { value: "", text: "Selecciona un estado" }),
      options.map((value) => h("option", { value, text: labelOf(BAG_STATUS, value) })),
    );
    const note = h("textarea", { id: "note", name: "note", rows: "3", maxlength: MAX_NOTE });
    const noteCount = h("p", { class: "hint", id: "note-count" });
    const submit = h("button", { type: "submit", class: "button", text: "Registrar cambio" });
    const form = h(
      "form",
      { id: "status-form", novalidate: true },
      field("status", "Nuevo estado *", select, "Solo se muestran los estados permitidos desde el estado actual."),
      field("location", "Ubicación * (máximo 120 caracteres)", h("input", { id: "location", name: "location", type: "text", maxlength: MAX_LOCATION, required: true })),
      h("div", { class: "field" }, h("label", { for: "note", text: `Nota (máximo ${MAX_NOTE} caracteres)` }), note, noteCount),
      submit,
    );
    attachCounter(note, noteCount, MAX_NOTE);

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearFieldErrors(form);
      clearMessage();
      const location = form.elements.location.value.trim();
      if (!select.value) setFieldError(select, "Selecciona el nuevo estado.");
      if (location.length < 1 || location.length > MAX_LOCATION) {
        setFieldError(form.elements.location, `La ubicación es obligatoria y admite hasta ${MAX_LOCATION} caracteres.`);
      }
      if (note.value.length > MAX_NOTE) setFieldError(note, `La nota admite hasta ${MAX_NOTE} caracteres.`);
      if (form.querySelector("[aria-invalid='true']")) {
        focusFirstInvalid(form);
        return;
      }
      const payload = { status: select.value, location };
      if (note.value.trim()) payload.note = note.value.trim();
      setSubmitting(submit, true);
      try {
        await apiPost(`/bags/${bag.id}/events`, payload);
        await load();
        showMessage("Estado actualizado. Se notificó al pasajero.", "success");
      } catch (err) {
        setSubmitting(submit, false);
        if (err.status === 409) {
          await load();
          showMessage("Transición no permitida. Se recargó el detalle porque el estado pudo haber cambiado.", "error");
        } else if (err.status === 404) {
          states.show("notfound");
        } else {
          for (const text of applyServerErrors(form, err)) showMessage(text, "error");
        }
      }
    });
    return form;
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
          h("dt", { text: "Dueño (id)" }),
          h("dd", { text: String(bag.owner_id) }),
          h("dt", { text: "Descripción" }),
          h("dd", { text: bag.description }),
          h("dt", { text: "Peso" }),
          h("dd", { text: bag.weight_kg === null ? "No registrado" : `${bag.weight_kg} kg` }),
        ),
        h("h2", { text: "Actualizar estado" }),
        buildStatusForm(bag),
        h("h2", { text: "Historial" }),
        history.length
          ? h("ol", { class: "history" }, history)
          : h("p", { class: "empty", text: "Aún no hay movimientos registrados." }),
      );
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  load();
}
