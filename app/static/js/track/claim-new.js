// /track/claims/new?bag_id=: claim form (ux-flows 5.4). Eligibility is a visual aid;
// the server decides (BR-05, BR-06) and its answer is shown in Spanish.
import { ApiError, apiGet, apiPost } from "../api.js";
import { getTicketSummary } from "../auth.js";
import { BAG_STATUS, CLAIM_TYPE, badge, labelOf, tagCode } from "../labels.js";
import { claimErrorMessage } from "../messages.js";
import { claimTypesForBag } from "../rules.js";
import {
  applyServerErrors,
  attachCounter,
  clearFieldErrors,
  clearMessage,
  createStates,
  focusFirstInvalid,
  getIdParam,
  h,
  link,
  setFieldError,
  setFlash,
  setSubmitting,
  showMessage,
} from "../ui.js";
import { startTrackPage } from "./page.js";

const MAX_DESCRIPTION = 1000;

if (startTrackPage()) {
  const bagId = getIdParam("bag_id");
  const states = createStates(document.getElementById("view"), {
    notFoundMessage: "No encontramos lo que buscas.",
    backHref: "/track",
    backLabel: "Volver a mi equipaje",
  });

  function successText(claimId) {
    const summary = getTicketSummary();
    const tail =
      summary && summary.email_notifications
        ? "Te avisaremos por correo cuando cambie su estado."
        : "Consulta aquí su estado cuando quieras con tu código de compra y tu documento de identidad.";
    return `Recibimos tu reclamo N° ${claimId}. ${tail}`;
  }

  /** After a 409 the bag is read again to link the claim that is already open. */
  async function showDuplicate() {
    showMessage(claimErrorMessage(new ApiError(409, null)), "error");
    try {
      const { data } = await apiGet(`/tracking/bags/${bagId}`);
      const href =
        data.open_claim_id !== null && data.open_claim_id !== undefined
          ? `/track/claims/view?id=${encodeURIComponent(data.open_claim_id)}`
          : "/track/claims";
      document.getElementById("alert-area").append(" ", link(href, "Ver mi reclamo"));
    } catch {
      document.getElementById("alert-area").append(" ", link("/track/claims", "Ver mis reclamos"));
    }
  }

  function buildForm(bag, types) {
    const radios = types.map((type) =>
      h(
        "div",
        { class: "choice" },
        h("input", { type: "radio", id: `type-${type}`, name: "type", value: type, required: true, checked: types.length === 1 }),
        h("label", { for: `type-${type}`, text: `Maleta ${labelOf(CLAIM_TYPE, type).toLowerCase()}` }),
      ),
    );
    const textarea = h("textarea", {
      id: "description",
      name: "description",
      rows: "5",
      maxlength: MAX_DESCRIPTION,
      required: true,
      placeholder: "Por ejemplo: la maleta no llegó en mi vuelo.",
    });
    const counter = h("p", { class: "hint", id: "description-count" });
    const submit = h("button", { type: "submit", class: "button", text: "Enviar reclamo" });
    const form = h(
      "form",
      { id: "claim-form", novalidate: true },
      h("fieldset", {}, h("legend", { text: "Tipo de reclamo *" }), radios),
      h(
        "div",
        { class: "field" },
        h("label", { for: "description", text: `Cuéntanos qué pasó * (máximo ${MAX_DESCRIPTION} caracteres)` }),
        textarea,
        counter,
      ),
      h(
        "div",
        { class: "actions" },
        submit,
        h("a", { class: "button button-secondary", href: `/track/bag?id=${encodeURIComponent(bag.id)}`, text: "Cancelar" }),
      ),
    );
    attachCounter(textarea, counter, MAX_DESCRIPTION);

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearFieldErrors(form);
      clearMessage();
      const chosen = form.querySelector("input[name='type']:checked");
      const description = textarea.value.trim();
      if (!chosen) setFieldError(form.querySelector("input[name='type']"), "Elige el tipo de reclamo.");
      if (description.length < 1) setFieldError(textarea, "Cuéntanos brevemente qué pasó.");
      else if (description.length > MAX_DESCRIPTION) {
        setFieldError(textarea, `La descripción admite hasta ${MAX_DESCRIPTION} caracteres.`);
      }
      if (form.querySelector("[aria-invalid='true']")) {
        focusFirstInvalid(form);
        return;
      }
      setSubmitting(submit, true);
      try {
        const { data } = await apiPost("/tracking/claims", { bag_id: bag.id, type: chosen.value, description });
        setFlash(successText(data.id));
        window.location.assign(`/track/claims/view?id=${encodeURIComponent(data.id)}`);
      } catch (err) {
        setSubmitting(submit, false);
        if (err.status === 409) await showDuplicate();
        else if (err.status === 404) states.show("notfound");
        else if (err.status === 422 && Array.isArray(err.detail)) {
          for (const text of applyServerErrors(form, err)) showMessage(text, "error");
        } else showMessage(claimErrorMessage(err), "error");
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
      const { data: bag } = await apiGet(`/tracking/bags/${bagId}`);
      const types = claimTypesForBag(bag.status);
      const summary = h("p", {}, "Maleta: ", tagCode(bag.tag_code), " ", badge(BAG_STATUS, bag.status));
      if (bag.open_claim_id !== null && bag.open_claim_id !== undefined) {
        states.content.replaceChildren(
          summary,
          h("p", { text: "Ya tienes un reclamo abierto para esta maleta." }),
          link(`/track/claims/view?id=${encodeURIComponent(bag.open_claim_id)}`, `Ver mi reclamo N° ${bag.open_claim_id}`),
        );
      } else if (types.length === 0) {
        states.content.replaceChildren(
          summary,
          h("p", { text: "Por ahora no se puede presentar un reclamo para esta maleta." }),
          link(`/track/bag?id=${encodeURIComponent(bag.id)}`, "Volver a la ruta de la maleta"),
        );
      } else {
        states.content.replaceChildren(summary, buildForm(bag, types));
      }
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  load();
}
