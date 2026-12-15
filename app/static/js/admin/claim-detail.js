import { apiGet, apiPatch } from "../api.js";
import { CLAIM_STATUS, CLAIM_TYPE, badge, formatDateTime, labelOf, overdueBadge, tagLink } from "../labels.js";
import { startPage } from "../layout.js";
import { commentRequiredFor, nextClaimStatuses } from "../rules.js";
import {
  applyServerErrors,
  attachCounter,
  clearFieldErrors,
  clearMessage,
  createStates,
  focusFirstInvalid,
  getIdParam,
  h,
  setFieldError,
  setSubmitting,
  showMessage,
} from "../ui.js";

const MAX_COMMENT = 1000;

if (startPage(["agent", "supervisor"])) {
  const claimId = getIdParam("id");
  const states = createStates(document.getElementById("view"), {
    backHref: "/admin/claims",
    backLabel: "Volver a reclamos",
  });

  function buildStatusForm(claim) {
    const options = nextClaimStatuses(claim.status);
    if (options.length === 0) {
      return h(
        "div",
        { class: "state-box" },
        h("p", { text: "Reclamo cerrado." }),
        h("p", { class: "preserve", text: claim.resolution_note ? `Nota de resolución: ${claim.resolution_note}` : "Sin nota de resolución." }),
      );
    }
    const radios = options.map((value) =>
      h(
        "div",
        { class: "choice" },
        h("input", { type: "radio", id: `status-${value}`, name: "status", value, required: true }),
        h("label", { for: `status-${value}`, text: labelOf(CLAIM_STATUS, value) }),
      ),
    );
    const comment = h("textarea", { id: "comment", name: "comment", rows: "4", maxlength: MAX_COMMENT });
    const counter = h("p", { class: "hint", id: "comment-count" });
    const submit = h("button", { type: "submit", class: "button", text: "Guardar cambio" });
    const form = h(
      "form",
      { id: "claim-status-form", novalidate: true },
      h("fieldset", {}, h("legend", { text: "Nuevo estado *" }), radios),
      h(
        "div",
        { class: "field" },
        h("label", { for: "comment", text: `Comentario (obligatorio para Resuelto y Rechazado, máximo ${MAX_COMMENT} caracteres)` }),
        comment,
        counter,
      ),
      submit,
    );
    attachCounter(comment, counter, MAX_COMMENT);

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearFieldErrors(form);
      clearMessage();
      const chosen = form.querySelector("input[name='status']:checked");
      const text = comment.value.trim();
      if (!chosen) {
        setFieldError(form.querySelector("input[name='status']"), "Elige el nuevo estado.");
      } else if (commentRequiredFor(chosen.value) && text.length === 0) {
        setFieldError(comment, "Indica un comentario para cerrar el reclamo.");
      }
      if (text.length > MAX_COMMENT) setFieldError(comment, `El comentario admite hasta ${MAX_COMMENT} caracteres.`);
      if (form.querySelector("[aria-invalid='true']")) {
        focusFirstInvalid(form);
        return;
      }
      const payload = { status: chosen.value };
      if (text) payload.comment = text;
      setSubmitting(submit, true);
      try {
        await apiPatch(`/claims/${claim.id}/status`, payload);
        await load();
        showMessage("Estado actualizado. Se notificó al pasajero.", "success");
      } catch (err) {
        setSubmitting(submit, false);
        if (err.status === 409) {
          await load();
          showMessage("Transición no permitida. Se recargó el detalle porque el estado pudo haber cambiado.", "error");
        } else if (err.status === 404) {
          states.show("notfound");
        } else if (err.status === 422 && typeof err.detail === "string") {
          setFieldError(comment, "Indica un comentario para cerrar el reclamo.");
          focusFirstInvalid(form);
        } else {
          for (const message of applyServerErrors(form, err)) showMessage(message, "error");
        }
      }
    });
    return form;
  }

  async function load() {
    if (claimId === null) {
      states.show("notfound");
      return;
    }
    states.show("loading");
    try {
      const { data: claim } = await apiGet(`/claims/${claimId}`);
      states.content.replaceChildren(
        h(
          "div",
          { class: "detail-header" },
          h("h2", { text: `Reclamo N° ${claim.id}` }),
          badge(CLAIM_STATUS, claim.status),
          claim.is_overdue ? overdueBadge() : null,
        ),
        h(
          "dl",
          { class: "detail-list" },
          h("dt", { text: "Maleta" }),
          h("dd", {}, tagLink(`/admin/bags/view?id=${claim.bag_id}`, claim.bag_tag_code)),
          h("dt", { text: "Tipo" }),
          h("dd", { text: labelOf(CLAIM_TYPE, claim.type) }),
          h("dt", { text: "Presentado" }),
          h("dd", { text: formatDateTime(claim.created_at) }),
          h("dt", { text: "Pasajero" }),
          h("dd", { text: claim.passenger_name }),
          h("dt", { text: "Código de compra" }),
          h("dd", { text: claim.ticket_code }),
          h("dt", { text: "Pasaporte" }),
          h("dd", { text: claim.passenger_document || "\u2014" }),
          h("dt", { text: "Descripción" }),
          h("dd", { class: "preserve", text: claim.description }),
          claim.resolved_at ? h("dt", { text: "Cerrado" }) : null,
          claim.resolved_at ? h("dd", { text: formatDateTime(claim.resolved_at) }) : null,
        ),
        h("h2", { text: "Cambiar estado" }),
        buildStatusForm(claim),
      );
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  load();
}
