// Session handling: token and user live in sessionStorage so the session ends
// when the tab closes. Nothing is hardcoded; the token comes from POST /auth/login.

const TOKEN_KEY = "bagtrack_token";
const USER_KEY = "bagtrack_user";

// Two UI portals share this app: "public" (passengers) and "admin" (agents and
// supervisors). The separation is a UI convenience; the API still enforces the
// role of every endpoint (ADR-0008).
export const PORTAL_ROLES = {
  public: ["passenger"],
  admin: ["agent", "supervisor"],
};

export const PORTAL_LOGIN = {
  public: "/login",
  admin: "/admin/login",
};

export const ROLE_HOME = {
  passenger: "/passenger/bags",
  agent: "/admin/bags",
  supervisor: "/admin/dashboard",
};

export const ROLE_LABELS = {
  passenger: "Pasajero",
  agent: "Agente",
  supervisor: "Supervisor",
};

export const PORTAL_MISMATCH = {
  public: {
    message: "Esta cuenta es de administración. Ingresa por el portal de administración.",
    href: "/admin/login",
    linkText: "Ir al portal de administración",
  },
  admin: {
    message: "Esta cuenta es de pasajero. Ingresa por el portal público.",
    href: "/login",
    linkText: "Ir al portal público",
  },
};

/** Portal that owns a role; unknown roles belong to the public portal. */
export function portalForRole(role) {
  return PORTAL_ROLES.admin.includes(role) ? "admin" : "public";
}

/** Portal of the current page, from <body data-portal="...">. Defaults to public. */
export function currentPortal() {
  const value = typeof document !== "undefined" && document.body ? document.body.dataset.portal : "";
  return value === "admin" ? "admin" : "public";
}

export function loginPathFor(portal) {
  return PORTAL_LOGIN[portal] || PORTAL_LOGIN.public;
}

export function homeFor(role) {
  return ROLE_HOME[role] || "/login";
}

/**
 * Pure decision for a login form: the portal only accepts its own roles. A
 * rejected account must not be saved (no token is kept in sessionStorage).
 * Returns {ok: true} or {ok: false, message, href, linkText}.
 */
export function checkLoginRole(portal, role) {
  if ((PORTAL_ROLES[portal] || []).includes(role)) return { ok: true };
  return { ok: false, ...PORTAL_MISMATCH[portal === "admin" ? "admin" : "public"] };
}

export function saveSession(loginResponse) {
  sessionStorage.setItem(TOKEN_KEY, loginResponse.access_token);
  sessionStorage.setItem(USER_KEY, JSON.stringify(loginResponse.user));
}

export function getToken() {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function getUser() {
  const raw = sessionStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    const user = JSON.parse(raw);
    return user && typeof user.role === "string" ? user : null;
  } catch {
    return null;
  }
}

export function clearSession() {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(USER_KEY);
}

export function hasSession() {
  return Boolean(getToken() && getUser());
}

/**
 * Pure access decision, kept free of browser globals so it can be unit tested.
 * Returns {ok: true} or {ok: false, redirect: <path>}.
 * - No session: the login of the page's portal.
 * - Role of the other portal: its entry point ("/admin" for staff on a public
 *   page, "/" for a passenger on an admin page), which routes by role.
 * - Right portal, wrong role (an agent on a supervisor-only page): own home.
 */
export function resolveAccess(user, allowedRoles, portal = "public") {
  if (!user) return { ok: false, redirect: loginPathFor(portal) };
  if (allowedRoles.includes(user.role)) return { ok: true };
  if (portalForRole(user.role) !== portal) {
    return { ok: false, redirect: portal === "admin" ? "/" : "/admin" };
  }
  return { ok: false, redirect: homeFor(user.role) };
}

/** Returns the stored user when the role is allowed; otherwise redirects and returns null. */
export function requireRole(allowedRoles) {
  const user = hasSession() ? getUser() : null;
  const decision = resolveAccess(user, allowedRoles, currentPortal());
  if (decision.ok) return user;
  window.location.replace(decision.redirect);
  return null;
}

/** True when a page restored from the back/forward cache no longer has a session. */
export function shouldLeaveOnPageShow(persisted, sessionActive) {
  return Boolean(persisted) && !sessionActive;
}

/** Ends the session and returns to the login of the portal the user is in. */
export function logout() {
  clearSession();
  window.location.assign(loginPathFor(currentPortal()));
}

/** Detail page of a bag or claim for the given role. */
export function detailPath(role, kind, id) {
  const base = role === "passenger" ? "/passenger" : "/admin";
  const segment = kind === "bag" ? "bags" : "claims";
  return `${base}/${segment}/view?id=${encodeURIComponent(id)}`;
}
