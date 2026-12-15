// /lost-bag: public "I lost my bag" flow (ADR-0010). Step 1 identifies the passenger with the
// flight number, passport and flight date; step 2 lists the bags registered under them and lets
// them start a claim per bag. The claim itself reuses the existing form (/track/claims/new) and
// ends on the existing claim view. The passport lives in its input until the request is sent
// and is cleared after it; only the ticket token and summary are kept (sessionStorage).
import { apiGet, apiPost } from "./api.js";
import { clearTicketSession, endLookup, getTicketSummary, hasTicketSession, saveTicketSession } from "./auth.js";
import {
  BAG_STATUS,
  BAG_STATUS_HELP,
  CLAIM_TYPE,
  badge,
  formatDateTime,
  labelOf,
  routeText,
  tagCode,
} from "./labels.js";
import {
  claimChoices,
  claimNewPath,
  claimViewPath,
  describeFlightLookupError,
  foundBagsText,
  normalizeFlightNumber,
  validateLostBag,
} from "./lost-bag-rules.js";
import { formatCountdown, secondsLeft } from "./messages.js";
import {
  clearFieldErrors,
  clearMessage,
  focusFirstInvalid,
  h,
  setFieldError,
  setSubmitting,
  showMessage,
} from "./ui.js";

const DEFAULT_LOCKOUT_SECONDS = 900;
const NO_BAGS_TEXT =
  "Si ya entregaste tu equipaje en el mostrador, vuelve a consultar en unos minutos. Si lo entregaste hace tiempo, acércate al personal de la aerolínea.";

const form = document.getElementById("lost-form");
const numberInput = document.getElementById("flight-number");
const passportInput = document.getElementById("passport");
const dateInput = document.getElementById("flight-date");
const submit = document.getElementById("lost-submit");
const previewNode = document.getElementById("flight-number-preview");
const timerNode = document.getElementById("lockout-timer");
const identify = document.getElementById("identify");
const results = document.getElementById("results");
const header = document.getElementById("site-header");

let lockedUntil = 0;
let lockTimer = null;
let claimCounter = 0;

// ---- Header: brand, and "Terminar consulta" while a lookup is open ----

function mountHeader() {
  const open = hasTicketSession();
  const summary = getTicketSummary();
  const who = summary ? `Compra ${summary.ticket_code} · ${summary.passenger_name}` : "Consulta abierta";
  header.replaceChildren(
    h(
      "div",
      { class: "header-inner" },
      h("a", { class: "brand", href: "/", text: "BagTrack" }),
      open
        ? h(
            "div",
            { class: "user-box" },
            h("span", { class: "ticket-who", text: who }),
            h("button", { type: "button", class: "button button-secondary", onclick: endLookup, text: "Terminar consulta" }),
          )
        : null,
    ),
  );
}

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

// ---- Step 2: the bags found under the passenger ----

function renderFlightCard(ticket) {
  return h(
    "div",
    { class: "ticket-card" },
    h("p", { class: "ticket-greeting", text: `Hola, ${ticket.passenger_name}` }),
    h(
      "dl",
      { class: "ticket-facts" },
      h("div", {}, h("dt", { text: "Vuelo" }), h("dd", { text: ticket.flight.number })),
      h("div", {}, h("dt", { text: "Ruta" }), h("dd", { text: routeText(ticket.flight) })),
      h("div", {}, h("dt", { text: "Salida" }), h("dd", { text: formatDateTime(ticket.flight.departure_at) })),
    ),
  );
}

/** Claim-type selector and "Crear reclamo" for a bag, or the reason it cannot be claimed. */
function renderClaimChoice(bag) {
  const choice = claimChoices(bag.status, bag.open_claim_id);
  const wrap = h("div", { class: "claim-choice" });
  claimCounter += 1;
  const suffix = String(claimCounter);

  if (choice.state === "open") {
    wrap.append(
      h("p", { class: "hint", text: "Ya tienes un reclamo abierto para esta maleta." }),
      h("a", { class: "button button-secondary", href: claimViewPath(choice.claimId), text: "Ver mi reclamo" }),
    );
    return wrap;
  }

  if (choice.state === "unavailable") {
    const reasonId = `claim-reason-${suffix}`;
    // aria-disabled keeps the button focusable so keyboard and screen reader users reach the reason.
    const disabled = h("button", {
      type: "button",
      class: "button button-secondary",
      "aria-disabled": "true",
      "aria-describedby": reasonId,
      text: "Crear reclamo",
    });
    disabled.addEventListener("click", (event) => event.preventDefault());
    wrap.append(disabled, h("p", { class: "hint claim-reason", id: reasonId, text: choice.reason }));
    return wrap;
  }

  const selectId = `claim-type-${suffix}`;
  const select = h(
    "select",
    { id: selectId, name: "type" },
    choice.options.map((option) =>
      h("option", {
        value: option.type,
        selected: option.type === choice.defaultType,
        disabled: !option.enabled,
        text: option.enabled
          ? labelOf(CLAIM_TYPE, option.type)
          : `${labelOf(CLAIM_TYPE, option.type)} (no disponible para esta maleta)`,
      }),
    ),
  );
  wrap.append(
    h("div", { class: "field" }, h("label", { for: selectId, text: "Tipo de reclamo" }), select),
    h("button", {
      type: "button",
      class: "button",
      onclick: () => window.location.assign(claimNewPath(bag.id, select.value)),
      text: "Crear reclamo",
    }),
  );
  return wrap;
}

function renderBag(bag) {
  return h(
    "li",
    { class: "bag-card" },
    h("div", { class: "bag-card-head" }, tagCode(bag.tag_code), badge(BAG_STATUS, bag.status)),
    h("p", { class: "bag-card-desc", text: bag.description }),
    h("p", { class: "bag-card-help", text: BAG_STATUS_HELP[bag.status] || "" }),
    h(
      "p",
      { class: "bag-card-where" },
      h("span", { class: "bag-card-label", text: "Última ubicación" }),
      h("strong", { text: bag.current_location || "Aún sin movimientos" }),
      bag.last_update_at ? h("span", { class: "muted", text: `Actualizado: ${formatDateTime(bag.last_update_at)}` }) : null,
    ),
    h(
      "div",
      { class: "bag-card-actions" },
      renderClaimChoice(bag),
      h("a", { class: "button button-secondary", href: `/track/bag?id=${encodeURIComponent(bag.id)}`, text: "Ver ruta" }),
    ),
  );
}

function showResults(ticket, bags) {
  identify.hidden = true;
  results.hidden = false;
  document.getElementById("page-title").textContent = "Tus maletas";
  const blocks = [
    h("h2", { id: "results-title", tabindex: "-1", text: foundBagsText(bags.length) }),
    renderFlightCard(ticket),
  ];
  if (bags.length === 0) {
    blocks.push(h("p", { text: NO_BAGS_TEXT }));
  } else {
    blocks.push(
      h("p", { class: "muted", text: "Elige el tipo de reclamo de cada maleta y créalo. Verás el registro de tu caso al terminar." }),
      h("ul", { class: "bag-list" }, bags.map(renderBag)),
    );
  }
  blocks.push(
    h(
      "p",
      { class: "actions" },
      h("a", { class: "button button-secondary", href: "/track/claims", text: "Ver mis reclamos" }),
      h("a", { class: "button button-secondary", href: "/track", text: "Ver mi compra" }),
    ),
    h("p", { class: "muted", text: "Por seguridad, esta consulta se cierra sola a los 30 minutos." }),
  );
  results.replaceChildren(...blocks);
  mountHeader();
  document.getElementById("results-title").focus();
}

/** A lookup that is still open in this tab: go straight to step 2. */
async function resume() {
  try {
    const [{ data: ticket }, { data: bags }] = await Promise.all([apiGet("/tracking/ticket"), apiGet("/tracking/bags")]);
    showResults(ticket, bags);
  } catch (err) {
    // A 401 already redirected; any other failure leaves the form usable.
    if (err.status === 404) clearTicketSession();
    mountHeader();
    showMessage("No pudimos recuperar tu consulta. Escribe tus datos de nuevo.", "error");
  }
}

// ---- Normalization feedback: show how the flight number will be read ----

numberInput.addEventListener("input", () => {
  const raw = numberInput.value;
  const normalized = normalizeFlightNumber(raw);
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

  const verdict = validateLostBag(numberInput.value, passportInput.value, dateInput.value);
  if (!verdict.ok) {
    if (verdict.errors.flight_number) setFieldError(numberInput, verdict.errors.flight_number);
    if (verdict.errors.cedula) setFieldError(passportInput, verdict.errors.cedula);
    if (verdict.errors.flight_date) setFieldError(dateInput, verdict.errors.flight_date);
    focusFirstInvalid(form);
    return;
  }

  setSubmitting(submit, true, "Buscando...");
  submit.classList.add("is-loading");
  try {
    const { data } = await apiPost("/tracking/lookup-by-flight", verdict.payload, { auth: false });
    saveTicketSession(data);
    passportInput.value = "";
    submit.classList.remove("is-loading");
    setSubmitting(submit, false);
    showResults(data.ticket, data.bags);
  } catch (err) {
    setSubmitting(submit, false);
    submit.classList.remove("is-loading");
    const result = describeFlightLookupError(err);
    if (result.clearCedula) passportInput.value = "";
    if (result.fields.flight_number) setFieldError(numberInput, result.fields.flight_number);
    if (result.fields.cedula) setFieldError(passportInput, result.fields.cedula);
    if (result.fields.flight_date) setFieldError(dateInput, result.fields.flight_date);
    if (result.kind === "validation" && form.querySelector("[aria-invalid='true']")) {
      focusFirstInvalid(form);
    } else {
      showMessage(result.message, "error");
    }
    if (result.kind === "locked") startLockout(result.retryAfter);
  }
});

// ---- Start ----

mountHeader();
if (hasTicketSession()) resume();
// Back/forward cache: the stored lookup may have ended on another page.
window.addEventListener("pageshow", (event) => {
  if (event.persisted && !hasTicketSession() && !results.hidden) window.location.reload();
});
