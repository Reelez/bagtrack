// DOM helpers. Every dynamic value reaches the page as a text node or through
// setAttribute with values the code builds itself; HTML strings are never parsed.
import { currentPortal, getUser, homeFor, loginPathFor } from "./auth.js";

const FLASH_KEY = "bagtrack_flash";

/** Creates an element. Strings and numbers become text nodes (escaped by the DOM). */
export function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "text") {
      node.textContent = String(value);
    } else if (key.startsWith("on") && typeof value === "function") {
      node.addEventListener(key.slice(2).toLowerCase(), value);
    } else {
      node.setAttribute(key, value === true ? "" : String(value));
    }
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

export function clear(node) {
  node.replaceChildren();
  return node;
}

export function getParam(name) {
  return new URLSearchParams(window.location.search).get(name);
}

/** Positive integer from a query parameter, or null. */
export function getIdParam(name) {
  const raw = getParam(name);
  return raw && /^[0-9]+$/.test(raw) ? Number(raw) : null;
}

// ---- Global messages ----

export function showMessage(text, kind = "success", action = null) {
  const status = document.getElementById("message-area");
  const alert = document.getElementById("alert-area");
  if (!status || !alert) return;
  status.replaceChildren();
  alert.replaceChildren();
  const target = kind === "error" ? alert : status;
  const box = h("p", { class: `message message-${kind}`, tabindex: "-1", text: text });
  if (action) box.append(" ", h("a", { href: action.href, text: action.text }));
  target.append(box);
  box.focus();
}

export function clearMessage() {
  for (const id of ["message-area", "alert-area"]) {
    const area = document.getElementById(id);
    if (area) area.replaceChildren();
  }
}

/** Message to show on the next page (set before a redirect). */
export function setFlash(text) {
  sessionStorage.setItem(FLASH_KEY, text);
}

export function consumeFlash() {
  const text = sessionStorage.getItem(FLASH_KEY);
  if (text) {
    sessionStorage.removeItem(FLASH_KEY);
    showMessage(text, "success");
  }
}

/** Human readable text for any ApiError. */
export function errorText(err) {
  if (err && err.status === 0) return "No se pudo conectar con el servidor. Intenta de nuevo.";
  if (err && typeof err.detail === "string" && err.detail) return err.detail;
  if (err && Array.isArray(err.detail) && err.detail.length) {
    return err.detail.map((item) => item.msg).join(" ");
  }
  return "Ocurrió un error inesperado. Intenta de nuevo.";
}

// ---- Screen states (loading, empty, error, forbidden, not found, content) ----

/**
 * Builds one container per state inside `root` and returns a controller.
 * Options: emptyMessage, emptyImage ("bags", "claims" or "notifications"), notFoundMessage,
 * backHref, backLabel.
 */
export function createStates(root, options = {}) {
  const sections = {};
  let retry = () => {};
  const add = (name, node) => {
    node.dataset.state = name;
    node.hidden = true;
    root.append(node);
    sections[name] = node;
    return node;
  };

  add(
    "loading",
    h(
      "div",
      { role: "status" },
      h("p", { class: "loading-text", text: "Cargando..." }),
      h(
        "div",
        { class: "skeleton", "aria-hidden": "true" },
        h("span", { class: "skeleton-line" }),
        h("span", { class: "skeleton-line" }),
        h("span", { class: "skeleton-line" }),
        h("span", { class: "skeleton-line" }),
      ),
    ),
  );
  const emptyText = h("p", { text: options.emptyMessage || "No hay datos." });
  const empty = add(
    "empty",
    h(
      "div",
      { class: "empty" },
      options.emptyImage
        ? h("img", {
            src: `/static/img/empty-${options.emptyImage}.svg`,
            alt: "",
            width: "220",
            height: "170",
            "aria-hidden": "true",
          })
        : null,
      emptyText,
    ),
  );
  add(
    "error",
    h(
      "div",
      { class: "state-box" },
      h("p", { role: "alert", text: "No se pudo conectar con el servidor. Intenta de nuevo." }),
      h("button", { type: "button", class: "button", onclick: () => retry(), text: "Reintentar" }),
    ),
  );
  const user = getUser();
  add(
    "forbidden",
    h(
      "div",
      { class: "state-box" },
      h("p", { role: "alert", text: "No tienes permiso para ver esta página." }),
      h("a", { href: user ? homeFor(user.role) : loginPathFor(currentPortal()), text: "Ir al inicio" }),
    ),
  );
  add(
    "notfound",
    h(
      "div",
      { class: "state-box" },
      h("p", { role: "alert", text: options.notFoundMessage || "No se encontró el recurso." }),
      options.backHref
        ? h("a", { href: options.backHref, text: options.backLabel || "Volver" })
        : null,
    ),
  );
  const content = add("content", h("div", { class: "content" }));

  const controller = {
    content,
    show(name) {
      for (const [key, node] of Object.entries(sections)) node.hidden = key !== name;
    },
    setEmpty(text) {
      emptyText.textContent = text;
    },
    onRetry(fn) {
      retry = fn;
    },
    /** Maps an ApiError to the matching state. */
    fail(err) {
      if (err && err.status === 403) controller.show("forbidden");
      else if (err && err.status === 404) controller.show("notfound");
      else controller.show("error");
    },
  };
  return controller;
}

// ---- Forms ----

function errorIdFor(input) {
  return `${input.id || input.name}-error`;
}

export function setFieldError(input, message) {
  const id = errorIdFor(input);
  const container = input.closest(".field") || input.parentElement;
  let node = document.getElementById(id);
  if (!node) {
    node = h("p", { class: "field-error", id: id });
    container.append(node);
  }
  node.textContent = message;
  input.setAttribute("aria-invalid", "true");
  const described = (input.getAttribute("aria-describedby") || "").split(" ").filter(Boolean);
  if (!described.includes(id)) described.push(id);
  input.setAttribute("aria-describedby", described.join(" "));
}

export function clearFieldErrors(form) {
  for (const node of form.querySelectorAll(".field-error")) node.remove();
  for (const input of form.querySelectorAll("[aria-invalid]")) {
    input.removeAttribute("aria-invalid");
    const kept = (input.getAttribute("aria-describedby") || "")
      .split(" ")
      .filter((id) => id && !id.endsWith("-error"));
    if (kept.length) input.setAttribute("aria-describedby", kept.join(" "));
    else input.removeAttribute("aria-describedby");
  }
}

/** Moves focus to the first invalid control of the form. */
export function focusFirstInvalid(form) {
  const first = form.querySelector("[aria-invalid='true']");
  if (first) first.focus();
}

/**
 * Applies an ApiError from a form submission. 422 schema errors are placed next
 * to the field named by the last element of `loc`; everything else is returned
 * as a list of general messages for the message area.
 */
export function applyServerErrors(form, err) {
  const general = [];
  if (err && Array.isArray(err.detail)) {
    for (const item of err.detail) {
      const name = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
      const input = name ? form.querySelector(`[name="${String(name)}"]`) : null;
      if (input) setFieldError(input, item.msg);
      else general.push(item.msg);
    }
  } else {
    general.push(errorText(err));
  }
  focusFirstInvalid(form);
  return general;
}

/** Disables the button while a request is in flight (avoids duplicate submits). */
export function setSubmitting(button, busy, busyLabel = "Enviando...") {
  if (busy) {
    button.dataset.label = button.textContent;
    button.textContent = busyLabel;
    button.disabled = true;
  } else {
    button.textContent = button.dataset.label || button.textContent;
    button.disabled = false;
  }
}

/** A labelled control wrapper: <div class="field"><label/><control/><hint/></div>. */
export function field(id, labelText, control, hint) {
  return h(
    "div",
    { class: "field" },
    h("label", { for: id, text: labelText }),
    control,
    hint ? h("p", { class: "hint", id: `${id}-hint`, text: hint }) : null,
  );
}

/** Adds the options of a {value: {label}} map to a <select>. */
export function fillSelect(select, map, allLabel) {
  select.replaceChildren();
  if (allLabel) select.append(h("option", { value: "", text: allLabel }));
  for (const [value, entry] of Object.entries(map)) {
    select.append(h("option", { value: value, text: entry.label }));
  }
}

/** Live "n/max" counter for a textarea or input. */
export function attachCounter(input, counterNode, max) {
  const update = () => {
    counterNode.textContent = `${input.value.length}/${max}`;
  };
  input.addEventListener("input", update);
  update();
}

// ---- Tables and pagination ----

/**
 * columns: [{header, numeric?, cell(row) -> Node|string}]. `numeric` right-aligns the column.
 * rowClass(row) may return a class name for the row (for example to flag overdue rows).
 */
export function renderTable(caption, columns, rows, rowClass = null) {
  const head = h(
    "tr",
    {},
    columns.map((col) => h("th", { scope: "col", class: col.numeric ? "num" : null, text: col.header })),
  );
  const body = rows.map((row) =>
    h(
      "tr",
      { class: rowClass ? rowClass(row) : null },
      columns.map((col) => h("td", { class: col.numeric ? "num" : null }, col.cell(row))),
    ),
  );
  return h(
    "div",
    { class: "table-wrap" },
    h("table", {}, h("caption", { text: caption }), h("thead", {}, head), h("tbody", {}, body)),
  );
}

/**
 * Previous/next pager. The API returns no total (gap B6), so "Next" is
 * disabled when the page came back shorter than `limit`.
 */
export function createPager(limit, onChange) {
  let offset = 0;
  const prev = h("button", { type: "button", class: "button button-secondary", text: "Anterior" });
  const next = h("button", { type: "button", class: "button button-secondary", text: "Siguiente" });
  const info = h("span", { class: "pager-info" });
  const node = h("nav", { class: "pager", "aria-label": "Paginación" }, prev, info, next);
  prev.addEventListener("click", () => {
    offset = Math.max(0, offset - limit);
    onChange(offset);
  });
  next.addEventListener("click", () => {
    offset += limit;
    onChange(offset);
  });
  return {
    node,
    get offset() {
      return offset;
    },
    reset() {
      offset = 0;
    },
    update(count) {
      prev.disabled = offset === 0;
      next.disabled = count < limit;
      info.textContent = count ? `Mostrando ${offset + 1} a ${offset + count}` : "";
      node.hidden = offset === 0 && count < limit;
    },
  };
}

/**
 * Counts a figure up from zero to `target` (text only). Without motion, or for
 * values that are not positive integers, the final value is written at once.
 */
export function countUp(node, target, duration = 650) {
  const end = Number(target);
  const still =
    typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  node.textContent = String(target);
  if (still || !Number.isInteger(end) || end < 1) return;
  const start = performance.now();
  const step = (now) => {
    const progress = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    node.textContent = String(progress === 1 ? end : Math.round(end * eased));
    if (progress < 1) requestAnimationFrame(step);
  };
  node.textContent = "0";
  requestAnimationFrame(step);
}

export function link(href, text) {
  return h("a", { href: href, text: text });
}
