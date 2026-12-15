// Landing page of the public portal: the ticket lookup form (ADR-0009, ux-flows 5.1).
// Only the lookup token and the ticket summary are kept, in sessionStorage. The ID
// document lives in the input until the request is sent and is cleared after it.
import { apiPost } from "./api.js";
import { clearTicketSession, getTicketSummary, hasTicketSession, saveTicketSession } from "./auth.js";
import { describeLookupError, ENDED_MESSAGE, EXPIRED_MESSAGE, formatCountdown, secondsLeft } from "./messages.js";
import { normalizeTicketCode, validateLookup } from "./normalize.js";
import {
  clearFieldErrors,
  clearMessage,
  focusFirstInvalid,
  getParam,
  setFieldError,
  setSubmitting,
  showMessage,
} from "./ui.js";

const DEFAULT_LOCKOUT_SECONDS = 900;

const form = document.getElementById("lookup-form");
const codeInput = document.getElementById("ticket-code");
const cedulaInput = document.getElementById("cedula");
const submit = document.getElementById("lookup-submit");
const previewNode = document.getElementById("ticket-code-preview");
const timerNode = document.getElementById("lockout-timer");
const openNotice = document.getElementById("open-lookup");
const openText = document.getElementById("open-lookup-text");
const endButton = document.getElementById("end-lookup");

let lockedUntil = 0;
let lockTimer = null;

// ---- Notices from other pages (?expired=1, ?ended=1) ----

if (getParam("expired")) showMessage(EXPIRED_MESSAGE, "error");
else if (getParam("ended")) showMessage(ENDED_MESSAGE, "success");
// The notice is shown once; the address bar goes back to the plain landing URL.
if (getParam("expired") || getParam("ended")) window.history.replaceState(null, "", "/");

// ---- A lookup that is still open in this tab ----

function renderOpenNotice() {
  const open = hasTicketSession();
  openNotice.hidden = !open;
  if (!open) return;
  const summary = getTicketSummary();
  openText.textContent = summary
    ? `Tienes una consulta abierta de la compra ${summary.ticket_code}.`
    : "Tienes una consulta abierta.";
}

endButton.addEventListener("click", () => {
  clearTicketSession();
  renderOpenNotice();
  showMessage(ENDED_MESSAGE, "success");
});

renderOpenNotice();
// Back/forward cache: the stored lookup may have ended on another page.
window.addEventListener("pageshow", (event) => {
  if (event.persisted) renderOpenNotice();
});

// ---- Lockout after too many failed attempts (429) ----

function stopLockout() {
  if (lockTimer !== null) window.clearInterval(lockTimer);
  lockTimer = null;
  lockedUntil = 0;
  timerNode.hidden = true;
  timerNode.textContent = "";
  submit.disabled = false;
}

function tickLockout() {
  const left = secondsLeft(lockedUntil, Date.now());
  if (left <= 0) {
    stopLockout();
    clearMessage();
    showMessage("Ya puedes intentarlo de nuevo.", "success");
    return;
  }
  timerNode.textContent = `Podrás intentarlo de nuevo en ${formatCountdown(left)}.`;
}

function startLockout(retryAfter) {
  const seconds = retryAfter === null ? DEFAULT_LOCKOUT_SECONDS : retryAfter;
  lockedUntil = Date.now() + seconds * 1000;
  submit.disabled = true;
  timerNode.hidden = false;
  tickLockout();
  if (lockTimer === null) lockTimer = window.setInterval(tickLockout, 1000);
}

// ---- Normalization feedback: show how the code will be read ----

codeInput.addEventListener("input", () => {
  const raw = codeInput.value;
  const normalized = normalizeTicketCode(raw);
  const changed = normalized !== "" && normalized !== raw;
  previewNode.hidden = !changed;
  previewNode.textContent = changed ? `Se leerá como ${normalized}` : "";
});

// ---- Submit ----

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (lockedUntil > Date.now()) return;
  clearFieldErrors(form);
  clearMessage();

  const verdict = validateLookup(codeInput.value, cedulaInput.value);
  if (!verdict.ok) {
    if (verdict.errors.ticket_code) setFieldError(codeInput, verdict.errors.ticket_code);
    if (verdict.errors.cedula) setFieldError(cedulaInput, verdict.errors.cedula);
    focusFirstInvalid(form);
    return;
  }

  setSubmitting(submit, true, "Consultando...");
  submit.classList.add("is-loading");
  try {
    const { data } = await apiPost("/tracking/lookup", verdict.payload, { auth: false });
    saveTicketSession(data);
    cedulaInput.value = "";
    window.location.assign("/track");
  } catch (err) {
    setSubmitting(submit, false);
    submit.classList.remove("is-loading");
    const result = describeLookupError(err);
    if (result.clearCedula) cedulaInput.value = "";
    if (result.fields.ticket_code) setFieldError(codeInput, result.fields.ticket_code);
    if (result.fields.cedula) setFieldError(cedulaInput, result.fields.cedula);
    if (result.kind === "validation" && form.querySelector("[aria-invalid='true']")) {
      focusFirstInvalid(form);
    } else {
      showMessage(result.message, "error");
    }
    if (result.kind === "locked") startLockout(result.retryAfter);
  }
});
