// Shared header and navigation, drawn per role into <header id="site-header">.
import { apiGet } from "./api.js";
import {
  PORTAL_ROLES,
  ROLE_LABELS,
  hasSession,
  loginPathFor,
  logout,
  requireRole,
  shouldLeaveOnPageShow,
} from "./auth.js";
import { consumeFlash, h } from "./ui.js";

const ADMIN_NOTIFICATIONS = { href: "/admin/notifications", text: "Notificaciones", badge: true };
// Static architecture diagram; opens in a new tab so the staff session is untouched.
export const ARCHITECTURE_LINK = {
  href: "/static/diagrams/architecture.html",
  text: "Arquitectura",
  external: true,
};

export const NAV_BY_ROLE = {
  agent: [
    { href: "/admin/bags", text: "Maletas" },
    { href: "/admin/claims", text: "Reclamos" },
    { href: "/admin/bags/new", text: "Registrar maleta" },
    ADMIN_NOTIFICATIONS,
    ARCHITECTURE_LINK,
  ],
  supervisor: [
    { href: "/admin/dashboard", text: "Panel" },
    { href: "/admin/bags", text: "Maletas" },
    { href: "/admin/claims", text: "Reclamos" },
    { href: "/admin/bags/new", text: "Registrar maleta" },
    ADMIN_NOTIFICATIONS,
    ARCHITECTURE_LINK,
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
    const anchor = h("a", {
      href: item.href,
      text: item.text,
      class: item.external ? "nav-diagram" : null,
      target: item.external ? "_blank" : null,
      rel: item.external ? "noopener" : null,
    });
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
      h("span", { class: "brand", text: "BagTrack Administración" }),
      h("nav", { "aria-label": "Principal" }, h("ul", { class: "nav-list" }, items)),
      h(
        "div",
        { class: "user-box" },
        h("span", { class: "role-badge", text: ROLE_LABELS[user.role] || user.role }),
        h("span", { text: user.name }),
        h("button", { type: "button", class: "button button-secondary", onclick: logout, text: "Salir" }),
      ),
    ),
  );
}

/**
 * Common start of every staff page. Returns the user, or null after redirecting.
 * Without explicit roles the page accepts every staff role.
 */
export function startPage(allowedRoles = PORTAL_ROLES.admin) {
  const user = requireRole(allowedRoles);
  if (!user) return null;
  // A bfcache-restored page skips the scripts: re-check the session after logout.
  window.addEventListener("pageshow", (event) => {
    if (shouldLeaveOnPageShow(event.persisted, hasSession())) {
      window.location.replace(loginPathFor("admin"));
    }
  });
  mountLayout(user);
  consumeFlash();
  return user;
}
