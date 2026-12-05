import { apiPost } from "./api.js";
import {
  applyServerErrors,
  clearFieldErrors,
  clearMessage,
  focusFirstInvalid,
  setFieldError,
  setSubmitting,
  showMessage,
} from "./ui.js";
import { MAX_PASSWORD_BYTES, byteLength, isValidEmail } from "./rules.js";

const form = document.getElementById("register-form");
const submit = form.querySelector("button[type='submit']");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFieldErrors(form);
  clearMessage();
  const { name, email, password } = form.elements;
  const nameValue = name.value.trim();
  const emailValue = email.value.trim();

  if (nameValue.length < 1 || nameValue.length > 120) {
    setFieldError(name, "El nombre debe tener entre 1 y 120 caracteres.");
  }
  if (!isValidEmail(emailValue)) {
    setFieldError(email, "Ingresa un correo electrónico válido.");
  }
  if (password.value.length < 8) {
    setFieldError(password, "La contraseña debe tener al menos 8 caracteres.");
  } else if (byteLength(password.value) > MAX_PASSWORD_BYTES) {
    setFieldError(password, "La contraseña es demasiado larga (máximo 72 bytes).");
  }
  if (form.querySelector("[aria-invalid='true']")) {
    focusFirstInvalid(form);
    return;
  }

  setSubmitting(submit, true);
  try {
    await apiPost(
      "/auth/register",
      { name: nameValue, email: emailValue, password: password.value },
      { auth: false },
    );
    window.location.assign("/login?registered=1");
  } catch (err) {
    setSubmitting(submit, false);
    if (err.status === 409) {
      setFieldError(email, "Ese correo ya está registrado.");
      focusFirstInvalid(form);
    } else {
      for (const text of applyServerErrors(form, err)) showMessage(text, "error");
    }
  }
});
