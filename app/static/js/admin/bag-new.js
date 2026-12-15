import { apiPost } from "../api.js";
import { startPage } from "../layout.js";
import { TAG_CODE_PATTERN, isValidEmail } from "../rules.js";
import {
  applyServerErrors,
  attachCounter,
  clearFieldErrors,
  clearMessage,
  field,
  focusFirstInvalid,
  h,
  setFieldError,
  setFlash,
  setSubmitting,
  showMessage,
} from "../ui.js";

const MAX_DESCRIPTION = 255;
const MAX_LOCATION = 120;

if (startPage(["agent", "supervisor"])) {
  const view = document.getElementById("view");

  const description = h("input", { id: "description", name: "description", type: "text", maxlength: MAX_DESCRIPTION, required: true });
  const counter = h("p", { class: "hint", id: "description-count" });
  const submit = h("button", { type: "submit", class: "button", text: "Registrar maleta" });
  const form = h(
    "form",
    { id: "bag-form", novalidate: true },
    field("tag_code", "Código de etiqueta *", h("input", { id: "tag_code", name: "tag_code", type: "text", maxlength: 9, placeholder: "BT-123456", autocomplete: "off", required: true, "aria-describedby": "tag_code-hint" }), "Formato BT- seguido de 6 dígitos."),
    field("owner_email", "Correo del pasajero *", h("input", { id: "owner_email", name: "owner_email", type: "email", autocomplete: "off", required: true })),
    field("flight_number", "Número de vuelo *", h("input", { id: "flight_number", name: "flight_number", type: "text", maxlength: 10, autocomplete: "off", required: true })),
    field("departure_date", "Fecha de salida", h("input", { id: "departure_date", name: "departure_date", type: "date", "aria-describedby": "departure_date-hint" }), "Solo si hay varios vuelos con ese número."),
    h("div", { class: "field" }, h("label", { for: "description", text: `Descripción * (máximo ${MAX_DESCRIPTION} caracteres)` }), description, counter),
    field("weight_kg", "Peso (kg)", h("input", { id: "weight_kg", name: "weight_kg", type: "number", min: "0.01", step: "0.01" })),
    field("location", "Ubicación inicial", h("input", { id: "location", name: "location", type: "text", maxlength: MAX_LOCATION, placeholder: "Mostrador de registro" })),
    h("div", { class: "actions" }, submit, h("a", { class: "button button-secondary", href: "/admin/bags", text: "Cancelar" })),
  );
  attachCounter(description, counter, MAX_DESCRIPTION);
  view.append(form);

  function validate() {
    const f = form.elements;
    if (!TAG_CODE_PATTERN.test(f.tag_code.value.trim())) {
      setFieldError(f.tag_code, "La etiqueta debe tener el formato BT- seguido de 6 dígitos.");
    }
    if (!isValidEmail(f.owner_email.value.trim())) {
      setFieldError(f.owner_email, "Ingresa un correo electrónico válido.");
    }
    if (!f.flight_number.value.trim()) setFieldError(f.flight_number, "Ingresa el número de vuelo.");
    const text = f.description.value.trim();
    if (text.length < 1 || text.length > MAX_DESCRIPTION) {
      setFieldError(f.description, `La descripción es obligatoria y admite hasta ${MAX_DESCRIPTION} caracteres.`);
    }
    if (f.weight_kg.value !== "" && !(Number(f.weight_kg.value) > 0)) {
      setFieldError(f.weight_kg, "El peso debe ser mayor que 0.");
    }
    if (f.location.value.trim().length > MAX_LOCATION) {
      setFieldError(f.location, `La ubicación admite hasta ${MAX_LOCATION} caracteres.`);
    }
  }

  function buildPayload() {
    const f = form.elements;
    const payload = {
      tag_code: f.tag_code.value.trim(),
      owner_email: f.owner_email.value.trim(),
      flight_number: f.flight_number.value.trim(),
      description: f.description.value.trim(),
    };
    // Empty optional fields are not sent (the server applies its defaults).
    if (f.departure_date.value) payload.departure_date = f.departure_date.value;
    if (f.weight_kg.value !== "") payload.weight_kg = Number(f.weight_kg.value);
    if (f.location.value.trim()) payload.location = f.location.value.trim();
    return payload;
  }

  function showBagError(err) {
    const f = form.elements;
    const detail = typeof err.detail === "string" ? err.detail : "";
    if (err.status === 409 && detail.includes("departure_date")) {
      setFieldError(f.departure_date, "Vuelo ambiguo: indica la fecha de salida.");
    } else if (err.status === 409) {
      setFieldError(f.tag_code, "El código de etiqueta ya existe.");
    } else if (err.status === 404) {
      showMessage("No existe el vuelo o el pasajero indicado.", "error");
    } else if (err.status === 422 && typeof err.detail === "string") {
      setFieldError(f.owner_email, "El dueño de la maleta debe ser un pasajero.");
    } else if (err.status === 403) {
      showMessage("No tienes permiso para registrar maletas.", "error");
    } else {
      for (const text of applyServerErrors(form, err)) showMessage(text, "error");
    }
    focusFirstInvalid(form);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearFieldErrors(form);
    clearMessage();
    validate();
    if (form.querySelector("[aria-invalid='true']")) {
      focusFirstInvalid(form);
      return;
    }
    setSubmitting(submit, true);
    try {
      const { data } = await apiPost("/bags", buildPayload());
      setFlash("Maleta registrada.");
      window.location.assign(`/admin/bags/view?id=${encodeURIComponent(data.id)}`);
    } catch (err) {
      setSubmitting(submit, false);
      showBagError(err);
    }
  });
}
