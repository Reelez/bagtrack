// Shared header and navigation, drawn per role into <header id="site-header">.
import { apiGet } from "./api.js";
import {
  ROLE_LABELS,
  PORTAL_ROLES,
  currentPortal,
  hasSession,
  loginPathFor,
  logout,
  requireRole,
  shouldLeaveOnPageShow,
} from "./auth.js";
import { consumeFlash, h } from "./ui.js";

const NOTIFICATIONS = { href: "/notifications", text: "Notificaciones", badge: true };
const ADMIN_NOTIFICATIONS = { href: "/admin/notifications", text: "Notificaciones", badge: true };

const BRAND_BY_PORTAL = { public: "BagTrack", admin: "BagTrack Administración" };

export const NAV_BY_ROLE = {
  passenger: [
    { href: "/passenger/bags", text: "Mis maletas" },
    { href: "/passenger/claims", text: "Mis reclamos" },
    NOTIFICATIONS,
  ],
  agent: [
    { href: "/admin/bags", text: "Maletas" },
    { href: "/admin/claims", text: "Reclamos" },
    { href: "/admin/bags/new", text: "Registrar maleta" },
    ADMIN_NOTIFICATIONS,
  ],
  supervisor: [
    { href: "/admin/dashboard", text: "Panel" },
    { href: "/admin/bags", text: "Maletas" },
    { href: "/admin/claims", text: "Reclamos" },
    { href: "/admin/bags/new", text: "Registrar maleta" },
    ADMIN_NOTIFICATIONS,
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
      h("span", { class: "brand", text: BRAND_BY_PORTAL[currentPortal()] }),
      h("nav", { "aria-label": "Principal" }, h("ul", { class: "nav-list" }, items)),
      h(
        "div",
        { class: "user-box" },
        currentPortal() === "admin"
          ? h("span", { class: "role-badge", text: ROLE_LABELS[user.role] || user.role })
          : null,
        h("span", { text: currentPortal() === "admin" ? user.name : `${user.name} (${ROLE_LABELS[user.role] || user.role})` }),
        h("button", { type: "button", class: "button button-secondary", onclick: logout, text: "Salir" }),
      ),
    ),
  );
}

/**
 * Common start of every authenticated page. Returns the user, or null after
 * redirecting. Without explicit roles the page accepts every role of its portal.
 */
export function startPage(allowedRoles = PORTAL_ROLES[currentPortal()]) {
  const user = requireRole(allowedRoles);
  if (!user) return null;
  // A bfcache-restored page skips the scripts: re-check the session after logout.
  window.addEventListener("pageshow", (event) => {
    if (shouldLeaveOnPageShow(event.persisted, hasSession())) {
      window.location.replace(loginPathFor(currentPortal()));
    }
  });
  mountLayout(user);
  consumeFlash();
  return user;
}
