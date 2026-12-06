// Single entry point to the REST API (same origin, prefix /api/v1).
import { clearSession, currentPortal, getToken, loginPathFor } from "./auth.js";

export const API_BASE = "/api/v1";

export class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === "string" ? detail : "Request failed");
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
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
 * call clears the session and redirects to the login screen.
 */
export async function apiRequest(method, path, body, options = {}) {
  const { auth = true } = options;
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth) {
    const token = getToken();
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
    clearSession();
    window.location.replace(`${loginPathFor(currentPortal())}?expired=1`);
  }
  throw new ApiError(response.status, data && data.detail !== undefined ? data.detail : null);
}

export const apiGet = (path) => apiRequest("GET", path);
export const apiPost = (path, body, options) => apiRequest("POST", path, body, options);
export const apiPatch = (path, body) => apiRequest("PATCH", path, body);
