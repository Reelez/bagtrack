// Single entry point to the REST API (same origin, prefix /api/v1).
import { currentPortal, expireSession, tokenForPortal } from "./auth.js";

export const API_BASE = "/api/v1";

export class ApiError extends Error {
  constructor(status, detail, retryAfter = null) {
    super(typeof detail === "string" ? detail : "Request failed");
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    // Seconds from the Retry-After header (429), or null.
    this.retryAfter = retryAfter;
  }
}

/** Seconds from a Retry-After header value ("900"); null when absent or not a whole number. */
export function parseRetryAfter(value) {
  if (value === null || value === undefined) return null;
  const text = String(value).trim();
  return /^[0-9]+$/.test(text) ? Number(text) : null;
}

/** Builds "?a=1&b=2" skipping empty values. */
export function buildQuery(params) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params || {})) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

/**
 * Calls the API and returns {status, data}. Throws ApiError otherwise.
 * status 0 means the server could not be reached. A 401 on an authenticated
 * call clears the session of the page's portal and redirects: the staff login,
 * or the lookup form on the landing page for the public portal.
 */
export async function apiRequest(method, path, body, options = {}) {
  const { auth = true } = options;
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth) {
    const token = tokenForPortal(currentPortal());
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network");
  }

  let data = null;
  if (response.status !== 204) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }

  if (response.ok) return { status: response.status, data };

  if (response.status === 401 && auth) {
    window.location.replace(expireSession(currentPortal()));
  }
  throw new ApiError(
    response.status,
    data && data.detail !== undefined ? data.detail : null,
    parseRetryAfter(response.headers.get("Retry-After")),
  );
}

export const apiGet = (path) => apiRequest("GET", path);
export const apiPost = (path, body, options) => apiRequest("POST", path, body, options);
export const apiPatch = (path, body) => apiRequest("PATCH", path, body);
