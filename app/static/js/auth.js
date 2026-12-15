// Session handling. Two kinds of session live in sessionStorage, so they end when
// the tab closes, and neither is hardcoded:
// - staff (agent, supervisor): token from POST /auth/login, admin portal only;
// - ticket lookup (passenger without an account, ADR-0009): token from
//   POST /tracking/lookup, public portal only. The ID document is never stored.

const TOKEN_KEY = "bagtrack_token";
const USER_KEY = "bagtrack_user";
const TICKET_TOKEN_KEY = "bagtrack_ticket_token";
const TICKET_KEY = "bagtrack_ticket";

export const STAFF_ROLES = ["agent", "supervisor"];

// Two UI portals share this app: "public" (ticket lookup, no login) and "admin"
// (agents and supervisors). The separation is a UI convenience; the API still
// validates the token type and the role of every endpoint (ADR-0008, ADR-0009).
export const PORTAL_ROLES = {
  public: [],
  admin: STAFF_ROLES,
};

// Where each portal sends someone without a valid session.
export const PORTAL_LOGIN = {
  public: "/",
  admin: "/admin/login",
};

export const ROLE_HOME = {
  agent: "/admin/bags",
  supervisor: "/admin/dashboard",
};

export const ROLE_LABELS = {
  agent: "Agente",
  supervisor: "Supervisor",
};

/** Portal that owns a role; only staff roles exist, anything else is public. */
export function portalForRole(role) {
  return STAFF_ROLES.includes(role) ? "admin" : "public";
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
  return ROLE_HOME[role] || PORTAL_LOGIN.admin;
}

/**
 * Pure decision for the staff login form: only staff roles are kept. A rejected
 * account must not be saved (no token is kept in sessionStorage).
 * Returns {ok: true} or {ok: false, message}.
 */
export function checkLoginRole(role) {
  if (STAFF_ROLES.includes(role)) return { ok: true };
  return { ok: false, message: "Esta cuenta no puede iniciar sesión aquí." };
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

// ---- Ticket lookup session (public portal) ----

/** Keeps the lookup token and the ticket summary. Never receives the ID document. */
export function saveTicketSession(lookupResponse) {
  sessionStorage.setItem(TICKET_TOKEN_KEY, lookupResponse.access_token);
  sessionStorage.setItem(TICKET_KEY, JSON.stringify(lookupResponse.ticket));
}

export function getTicketToken() {
  return sessionStorage.getItem(TICKET_TOKEN_KEY);
}

/** Stored TicketSummaryOut, or null when absent or damaged. */
export function getTicketSummary() {
  const raw = sessionStorage.getItem(TICKET_KEY);
  if (!raw) return null;
  try {
    const ticket = JSON.parse(raw);
    return ticket && typeof ticket.ticket_code === "string" ? ticket : null;
  } catch {
    return null;
  }
}

export function clearTicketSession() {
  sessionStorage.removeItem(TICKET_TOKEN_KEY);
  sessionStorage.removeItem(TICKET_KEY);
}

export function hasTicketSession() {
  return Boolean(getTicketToken());
}

/** Token the API client sends for the given portal. */
export function tokenForPortal(portal) {
  return portal === "admin" ? getToken() : getTicketToken();
}

/** Drops the session of a portal and returns the path to send the user to. */
export function expireSession(portal) {
  if (portal === "admin") clearSession();
  else clearTicketSession();
  return `${loginPathFor(portal)}?expired=1`;
}

/**
 * Pure access decision for staff pages, kept free of browser globals so it can be
 * unit tested. Returns {ok: true} or {ok: false, redirect: <path>}.
 * - No session: the staff login.
 * - Staff with the wrong role (an agent on a supervisor-only page): own home.
 */
export function resolveAccess(user, allowedRoles) {
  if (!user) return { ok: false, redirect: loginPathFor("admin") };
  if (allowedRoles.includes(user.role)) return { ok: true };
  return { ok: false, redirect: homeFor(user.role) };
}

/** Returns the stored staff user when the role is allowed; otherwise redirects and returns null. */
export function requireRole(allowedRoles) {
  const user = hasSession() ? getUser() : null;
  const decision = resolveAccess(user, allowedRoles);
  if (decision.ok) return user;
  window.location.replace(decision.redirect);
  return null;
}

/** True when a page restored from the back/forward cache no longer has a session. */
export function shouldLeaveOnPageShow(persisted, sessionActive) {
  return Boolean(persisted) && !sessionActive;
}

/** Ends the staff session and returns to the staff login. */
export function logout() {
  clearSession();
  window.location.assign(loginPathFor("admin"));
}

/** Ends the passenger lookup and returns to the landing page with a notice. */
export function endLookup() {
  clearTicketSession();
  window.location.assign("/?ended=1");
}

/** Detail page of a bag or claim in the admin portal. */
export function detailPath(kind, id) {
  const segment = kind === "bag" ? "bags" : "claims";
  return `/admin/${segment}/view?id=${encodeURIComponent(id)}`;
}
