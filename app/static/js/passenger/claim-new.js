import { apiGet, apiPost } from "../api.js";
import { BAG_STATUS, CLAIM_TYPE, badge, labelOf, tagCode } from "../labels.js";
import { startPage } from "../layout.js";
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
import { findOpenClaim } from "./open-claim.js";

const MAX_DESCRIPTION = 1000;

if (startPage(["passenger"])) {
  const bagId = getIdParam("bag_id");
  const states = createStates(document.getElementById("view"), {
    backHref: "/passenger/bags",
    backLabel: "Volver a mis maletas",
  });

  function buildForm(bag, types) {
    const radios = types.map((type, index) => {
      const id = `type-${type}`;
      return h(
        "div",
        { class: "choice" },
        h("input", { type: "radio", id, name: "type", value: type, required: true, checked: types.length === 1 || index === 0 }),
        h("label", { for: id, text: labelOf(CLAIM_TYPE, type) }),
      );
    });
    const textarea = h("textarea", {
      id: "description",
      name: "description",
      rows: "5",
      maxlength: MAX_DESCRIPTION,
      required: true,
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
        h("label", { for: "description", text: `Descripción * (máximo ${MAX_DESCRIPTION} caracteres)` }),
        textarea,
        counter,
      ),
      h("div", { class: "actions" }, submit, h("a", { class: "button button-secondary", href: `/passenger/bags/view?id=${bag.id}`, text: "Cancelar" })),
    );
    attachCounter(textarea, counter, MAX_DESCRIPTION);

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearFieldErrors(form);
      clearMessage();
      const chosen = form.querySelector("input[name='type']:checked");
      const description = textarea.value.trim();
      if (!chosen) setFieldError(form.querySelector("input[name='type']"), "Elige el tipo de reclamo.");
      if (description.length < 1) setFieldError(textarea, "Describe lo ocurrido.");
      else if (description.length > MAX_DESCRIPTION) {
        setFieldError(textarea, `La descripción admite hasta ${MAX_DESCRIPTION} caracteres.`);
      }
      if (form.querySelector("[aria-invalid='true']")) {
        focusFirstInvalid(form);
        return;
      }
      setSubmitting(submit, true);
      try {
        const { data } = await apiPost("/claims", { bag_id: bag.id, type: chosen.value, description });
        setFlash("Reclamo presentado. Recibirás una notificación cuando cambie su estado.");
        window.location.assign(`/passenger/claims/view?id=${data.id}`);
      } catch (err) {
        setSubmitting(submit, false);
        if (err.status === 409) {
          showMessage("Ya existe un reclamo abierto sobre esta maleta.", "error");
          const existing = await findOpenClaim(bag.id);
          document.getElementById("alert-area").append(
            link(existing ? `/passenger/claims/view?id=${existing.id}` : "/passenger/claims", "Ver mi reclamo"),
          );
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
      const { data: bag } = await apiGet(`/bags/${bagId}`);
      const types = claimTypesForBag(bag.status);
      const summary = h(
        "p",
        {},
        "Maleta: ",
        tagCode(bag.tag_code),
        " ",
        badge(BAG_STATUS, bag.status),
      );
      if (types.length === 0) {
        states.content.replaceChildren(
          summary,
          h("p", {
            text: `Aún no puedes presentar un reclamo: la maleta está en estado ${labelOf(BAG_STATUS, bag.status)}.`,
          }),
          link(`/passenger/bags/view?id=${bag.id}`, "Volver a la maleta"),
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
