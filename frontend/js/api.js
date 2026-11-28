const BASE = "/api/v1";
const KEY = "troyreece.session";

export const session = {
  get() { try { return JSON.parse(localStorage.getItem(KEY)); } catch { return null; } },
  set(v) { localStorage.setItem(KEY, JSON.stringify(v)); },
  clear() { localStorage.removeItem(KEY); },
};

export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}

export async function api(path, { method = "GET", body, raw = false } = {}) {
  const s = session.get();
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  if (s) headers["Authorization"] = `Bearer ${s.token}`;
  const res = await fetch(BASE + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  if (res.status === 401 && path !== "/auth/login") {
    session.clear();
    window.dispatchEvent(new Event("session-expired"));
  }
  if (!res.ok) {
    let detail = "Something went wrong. Try again.";
    try { detail = (await res.json()).detail || detail; } catch { /* keep default */ }
    throw new ApiError(typeof detail === "string" ? detail : "The request was not valid.", res.status);
  }
  return raw ? res : res.json();
}

export const qs = (obj) => {
  const p = new URLSearchParams();
  Object.entries(obj).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") p.set(k, v); });
  const s = p.toString();
  return s ? `?${s}` : "";
};
