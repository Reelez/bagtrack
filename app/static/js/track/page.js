// Common start of every /track page: guard, header and navigation.
import { endLookup, getTicketSummary, hasTicketSession, shouldLeaveOnPageShow } from "../auth.js";
import { consumeFlash, h } from "../ui.js";

const NAV = [
  { href: "/track", text: "Mi equipaje" },
  { href: "/track/claims", text: "Mis reclamos" },
];

function mountHeader(summary) {
  const header = document.getElementById("site-header");
  if (!header) return;
  const here = window.location.pathname;
  const items = NAV.map((item) => {
    const anchor = h("a", { href: item.href, text: item.text });
    if (item.href === here) anchor.setAttribute("aria-current", "page");
    return h("li", {}, anchor);
  });
  const who = summary ? `Compra ${summary.ticket_code} \u00b7 ${summary.passenger_name}` : "Consulta abierta";
  header.replaceChildren(
    h(
      "div",
      { class: "header-inner" },
      h("a", { class: "brand", href: "/", text: "BagTrack" }),
      h("nav", { "aria-label": "Principal" }, h("ul", { class: "nav-list" }, items)),
      h(
        "div",
        { class: "user-box" },
        h("span", { class: "ticket-who", text: who }),
        h("button", { type: "button", class: "button button-secondary", onclick: endLookup, text: "Terminar consulta" }),
      ),
    ),
  );
}

/**
 * Returns the stored ticket summary (possibly null) when a lookup is open, or
 * false after sending the visitor back to the landing page.
 */
export function startTrackPage() {
  if (!hasTicketSession()) {
    window.location.replace("/");
    return false;
  }
  // A bfcache-restored page skips the scripts: re-check after the lookup ended.
  window.addEventListener("pageshow", (event) => {
    if (shouldLeaveOnPageShow(event.persisted, hasTicketSession())) window.location.replace("/");
  });
  const summary = getTicketSummary();
  mountHeader(summary);
  consumeFlash();
  return { summary };
}

export const NOT_FOUND_TEXT = "No encontramos lo que buscas.";
