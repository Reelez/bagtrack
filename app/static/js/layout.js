// Shared header and navigation, drawn per role into <header id="site-header">.
import { apiGet } from "./api.js";
import { ROLE_LABELS, hasSession, logout, requireRole, shouldLeaveOnPageShow } from "./auth.js";
import { consumeFlash, h } from "./ui.js";

const NOTIFICATIONS = { href: "/notifications", text: "Notificaciones", badge: true };

export const NAV_BY_ROLE = {
  passenger: [
    { href: "/passenger/bags", text: "Mis maletas" },
    { href: "/passenger/claims", text: "Mis reclamos" },
    NOTIFICATIONS,
  ],
  agent: [
    { href: "/staff/bags", text: "Maletas" },
    { href: "/staff/claims", text: "Reclamos" },
    { href: "/staff/bags/new", text: "Registrar maleta" },
    NOTIFICATIONS,
  ],
  supervisor: [
    { href: "/supervisor/dashboard", text: "Panel" },
    { href: "/staff/bags", text: "Maletas" },
    { href: "/staff/claims", text: "Reclamos" },
    { href: "/staff/bags/new", text: "Registrar maleta" },
    NOTIFICATIONS,
  ],
};

async function loadUnreadCount(badgeNode) {
  try {
    const { data } = await apiGet("/notifications?limit=50");
    const unread = data.filter((item) => item.read_at === null).length;
    if (unread > 0) {
      badgeNode.textContent = String(unread);
      badgeNode.hidden = false;
      badgeNode.setAttribute("aria-label", `${unread} sin leer`);
    }
  } catch {
    // The badge is a convenience; the screen itself reports real errors.
  }
}

export function mountLayout(user) {
  const header = document.getElementById("site-header");
  if (!header) return;
  const here = window.location.pathname;
  const items = (NAV_BY_ROLE[user.role] || []).map((item) => {
    const anchor = h("a", { href: item.href, text: item.text });
    if (item.href === here) anchor.setAttribute("aria-current", "page");
    const children = [anchor];
    if (item.badge) {
      const badgeNode = h("span", { class: "count-badge", hidden: true });
      anchor.append(" ", badgeNode);
      loadUnreadCount(badgeNode);
    }
    return h("li", {}, children);
  });

  header.replaceChildren(
    h(
      "div",
      { class: "header-inner" },
      h("span", { class: "brand", text: "BagTrack" }),
      h("nav", { "aria-label": "Principal" }, h("ul", { class: "nav-list" }, items)),
      h(
        "div",
        { class: "user-box" },
        h("span", { text: `${user.name} (${ROLE_LABELS[user.role] || user.role})` }),
        h("button", { type: "button", class: "button button-secondary", onclick: logout, text: "Salir" }),
      ),
    ),
  );
}

/** Common start of every authenticated page. Returns the user, or null after redirecting. */
export function startPage(allowedRoles) {
  const user = requireRole(allowedRoles);
  if (!user) return null;
  // A bfcache-restored page skips the scripts: re-check the session after logout.
  window.addEventListener("pageshow", (event) => {
    if (shouldLeaveOnPageShow(event.persisted, hasSession())) {
      window.location.replace("/login");
    }
  });
  mountLayout(user);
  consumeFlash();
  return user;
}
