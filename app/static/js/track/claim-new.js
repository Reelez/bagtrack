// /track/claims/new?bag_id=: guided claim form with an in-page confirmation (ux-flows 5.4).
// Eligibility is a visual aid; the server decides (BR-05, BR-06) and its answer is shown in Spanish.
import { ApiError, apiGet, apiPost } from "../api.js";
import { getTicketSummary } from "../auth.js";
import { BAG_STATUS, CLAIM_STATUS, CLAIM_TYPE, badge, formatDateTime, labelOf, tagCode } from "../labels.js";
import { claimViewPath, LOST_BAG_PATH, parseClaimPreselect } from "../lost-bag-rules.js";
import { claimErrorMessage } from "../messages.js";
import { CLAIM_UNAVAILABLE_REASON, claimTypesForBag } from "../rules.js";
import {
  applyServerErrors,
  attachCounter,
  clearFieldErrors,
  clearMessage,
  createStates,
  focusFirstInvalid,
  getIdParam,
  getParam,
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
  // Set by the lost-bag page (ADR-0010): bag and type come preselected and the flow ends
  // on the claim view instead of the in-page confirmation. Both are ignored when invalid.
  const preselect = (allowedTypes) => parseClaimPreselect(getParam("type"), getParam("from"), allowedTypes);
  const states = createStates(document.getElementById("view"), {
    notFoundMessage: "No encontramos lo que buscas.",
    backHref: "/track",
    backLabel: "Volver a mi equipaje",
  });

  const TYPE_HELP = {
    retrasada: "La maleta no llegó con tu vuelo y sigue sin aparecer.",
    extraviada: "La maleta no se ha localizado y no sabemos dónde está.",
    danada: "La maleta llegó rota, abierta o con piezas dañadas.",
  };
  const PLACEHOLDER = {
    retrasada: "Por ejemplo: la maleta no llegó en mi vuelo y sigo sin noticias.",
    extraviada: "Por ejemplo: la maleta no apareció en la banda de equipaje.",
    danada: "Por ejemplo: el asa llegó rota y una rueda no gira.",
  };

  function followUpText() {
    const summary = getTicketSummary();
    return summary && summary.email_notifications
      ? "Te avisaremos por correo cuando cambie su estado."
      : "Consulta aquí su estado cuando quieras con tu ID de compra y tu número de pasaporte.";
  }

  /** Confirmation screen shown in place of the form once the claim is saved. */
  function showConfirmation(claim, bag) {
    const heading = h("h2", { id: "confirm-heading", tabindex: "-1", text: "Recibimos tu reclamo" });
    states.content.replaceChildren(
      h(
        "section",
        { class: "callout claim-confirm", "aria-labelledby": "confirm-heading" },
        heading,
        h("p", { class: "claim-ref" }, "Número de reclamo ", h("strong", { class: "mono", text: `N° ${claim.id}` })),
        h(
          "dl",
          { class: "detail-list" },
          h("dt", { text: "Maleta" }),
          h("dd", {}, tagCode(bag.tag_code)),
          h("dt", { text: "Tipo" }),
          h("dd", { text: labelOf(CLAIM_TYPE, claim.type) }),
          h("dt", { text: "Estado" }),
          h("dd", {}, badge(CLAIM_STATUS, claim.status)),
          h("dt", { text: "Presentado" }),
          h("dd", { text: formatDateTime(claim.created_at) }),
        ),
        h("p", { text: followUpText() }),
        h(
          "div",
          { class: "actions" },
          h("a", { class: "button", href: `/track/claims/view?id=${encodeURIComponent(claim.id)}`, text: "Ver mi reclamo" }),
          h("a", { class: "button button-secondary", href: "/track/claims", text: "Ver mis reclamos" }),
          h("a", { class: "button button-secondary", href: "/track", text: "Volver a mi equipaje" }),
        ),
      ),
    );
    document.getElementById("page-title").textContent = "Reclamo presentado";
    clearMessage();
    heading.focus();
    heading.scrollIntoView({ block: "start" });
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
        { class: "choice choice-help" },
        h("input", {
          type: "radio",
          id: `type-${type}`,
          name: "type",
          value: type,
          required: true,
          checked: types.length === 1 || preselect(types).type === type,
          "aria-describedby": `type-${type}-help`,
        }),
        h(
          "label",
          { for: `type-${type}` },
          `Maleta ${labelOf(CLAIM_TYPE, type).toLowerCase()}`,
          h("span", { class: "choice-note", id: `type-${type}-help`, text: TYPE_HELP[type] || "" }),
        ),
      ),
    );
    const textarea = h("textarea", {
      id: "description",
      name: "description",
      rows: "5",
      maxlength: MAX_DESCRIPTION,
      required: true,
      "aria-required": "true",
      "aria-describedby": "description-hint description-count",
      placeholder: PLACEHOLDER[types[0]] || "Cuéntanos qué pasó.",
    });
    const counter = h("p", { class: "hint", id: "description-count" });
    const submit = h("button", { type: "submit", class: "button", text: "Enviar reclamo" });
    const cancel = h("a", {
      class: "button button-secondary",
      href: preselect(types).fromLostBag ? LOST_BAG_PATH : `/track/bag?id=${encodeURIComponent(bag.id)}`,
      text: "Cancelar",
    });
    const form = h(
      "form",
      { id: "claim-form", novalidate: true, "aria-describedby": "form-note" },
      h("p", { id: "form-note", class: "hint", text: "Los campos marcados con * son obligatorios." }),
      h("fieldset", {}, h("legend", { text: "Tipo de reclamo *" }), radios),
      h(
        "div",
        { class: "field" },
        h("label", { for: "description", text: "Cuéntanos qué pasó *" }),
        h("p", {
          class: "hint",
          id: "description-hint",
          text: `Describe la maleta y lo ocurrido, en máximo ${MAX_DESCRIPTION} caracteres.`,
        }),
        textarea,
        counter,
      ),
      h("div", { class: "actions" }, submit, cancel),
    );
    attachCounter(textarea, counter, MAX_DESCRIPTION);
    // Typing fixes an error: clear it as soon as the field becomes valid.
    textarea.addEventListener("input", () => {
      if (textarea.getAttribute("aria-invalid") === "true" && textarea.value.trim().length > 0) clearFieldErrors(form);
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (submit.disabled) return;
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
      setSubmitting(submit, true, "Enviando reclamo...");
      cancel.setAttribute("aria-disabled", "true");
      form.setAttribute("aria-busy", "true");
      try {
        const { data } = await apiPost("/tracking/claims", { bag_id: bag.id, type: chosen.value, description });
        if (preselect(types).fromLostBag) {
          setFlash(`Recibimos tu reclamo. Tu número de reclamo es N° ${data.id}.`);
          window.location.assign(claimViewPath(data.id));
          return;
        }
        showConfirmation(data, bag);
      } catch (err) {
        setSubmitting(submit, false);
        cancel.removeAttribute("aria-disabled");
        form.removeAttribute("aria-busy");
        if (err.status === 409) await showDuplicate();
        else if (err.status === 404) states.show("notfound");
        else if (err.status === 422 && Array.isArray(err.detail)) {
          for (const text of applyServerErrors(form, err)) showMessage(text, "error");
        } else showMessage(claimErrorMessage(err), "error");
      }
    });
    return form;
  }

  function bagSummary(bag) {
    return h(
      "div",
      { class: "claim-bag" },
      h("p", { class: "claim-bag-title" }, "Maleta ", tagCode(bag.tag_code), " ", badge(BAG_STATUS, bag.status)),
      h("p", { class: "muted", text: bag.description }),
    );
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
      const summary = bagSummary(bag);
      if (bag.open_claim_id !== null && bag.open_claim_id !== undefined) {
        states.content.replaceChildren(
          summary,
          h("p", { text: "Ya tienes un reclamo abierto para esta maleta." }),
          link(`/track/claims/view?id=${encodeURIComponent(bag.open_claim_id)}`, `Ver mi reclamo N° ${bag.open_claim_id}`),
        );
      } else if (types.length === 0) {
        states.content.replaceChildren(
          summary,
          h("p", { text: `Por ahora no se puede presentar un reclamo para esta maleta. ${CLAIM_UNAVAILABLE_REASON}` }),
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
