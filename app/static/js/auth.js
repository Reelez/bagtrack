// Session handling: token and user live in sessionStorage so the session ends
// when the tab closes. Nothing is hardcoded; the token comes from POST /auth/login.

const TOKEN_KEY = "bagtrack_token";
const USER_KEY = "bagtrack_user";

export const ROLE_HOME = {
  passenger: "/passenger/bags",
  agent: "/staff/bags",
  supervisor: "/supervisor/dashboard",
};

export const ROLE_LABELS = {
  passenger: "Pasajero",
  agent: "Agente",
  supervisor: "Supervisor",
};

export function homeFor(role) {
  return ROLE_HOME[role] || "/login";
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
 */
export function resolveAccess(user, allowedRoles) {
  if (!user) return { ok: false, redirect: "/login" };
  if (allowedRoles.includes(user.role)) return { ok: true };
  return { ok: false, redirect: homeFor(user.role) };
}

/** Returns the stored user when the role is allowed; otherwise redirects and returns null. */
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

export function logout() {
  clearSession();
  window.location.assign("/login");
}

/** Detail page of a bag or claim for the given role. */
export function detailPath(role, kind, id) {
  const base = role === "passenger" ? "/passenger" : "/staff";
  const segment = kind === "bag" ? "bags" : "claims";
  return `${base}/${segment}/view?id=${encodeURIComponent(id)}`;
}
