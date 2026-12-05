import { apiPost } from "./api.js";
import { getUser, hasSession, homeFor, saveSession } from "./auth.js";
import {
  applyServerErrors,
  clearFieldErrors,
  clearMessage,
  focusFirstInvalid,
  getParam,
  setFieldError,
  setSubmitting,
  showMessage,
} from "./ui.js";
import { isValidEmail } from "./rules.js";

const form = document.getElementById("login-form");
const submit = form.querySelector("button[type='submit']");

if (hasSession()) {
  window.location.replace(homeFor(getUser().role));
}

if (getParam("expired")) showMessage("Tu sesión expiró. Inicia sesión de nuevo.", "error");
else if (getParam("registered")) showMessage("Cuenta creada. Inicia sesión.", "success");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFieldErrors(form);
  clearMessage();
  const email = form.elements.email;
  const password = form.elements.password;
  const emailValue = email.value.trim();

  if (!emailValue || !emailValue.includes("@")) {
    setFieldError(email, "Ingresa un correo electrónico válido.");
  } else if (!isValidEmail(emailValue)) {
    setFieldError(email, "El correo electrónico no tiene un formato válido.");
  }
  if (!password.value) setFieldError(password, "Ingresa tu contraseña.");
  if (form.querySelector("[aria-invalid='true']")) {
    focusFirstInvalid(form);
    return;
  }

  setSubmitting(submit, true);
  try {
    const { data } = await apiPost(
      "/auth/login",
      { email: emailValue, password: password.value },
      { auth: false },
    );
    saveSession(data);
    window.location.assign(homeFor(data.user.role));
  } catch (err) {
    setSubmitting(submit, false);
    if (err.status === 401) {
      showMessage("Correo o contraseña incorrectos.", "error");
    } else {
      for (const text of applyServerErrors(form, err)) showMessage(text, "error");
    }
  }
});
