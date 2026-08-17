const BASE = import.meta.env.VITE_API_URL || "/api/v1";

const TOKEN_KEY = "ticketing_token";

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t) => localStorage.setItem(TOKEN_KEY, t);
export const clearToken = () => localStorage.removeItem(TOKEN_KEY);

async function request(path, { method = "GET", json, form, withTotal } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let body;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form !== undefined) {
    body = form; // browser sets the multipart boundary
  }

  const response = await fetch(`${BASE}${path}`, { method, headers, body });

  if (response.status === 401) {
    clearToken();
    window.location.hash = "#/login";
    throw new Error("Your session has expired. Please sign in again.");
  }
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `Request failed (${response.status})`);
  }
  if (response.status === 204) return null;
  const data = await response.json();

  if (withTotal) {
    // Paginated endpoints return a plain list plus the full match count in a
    // header, so callers that don't page still get a usable array.
    const header = response.headers.get("X-Total-Count");
    return { items: data, total: header === null ? data.length : Number(header) };
  }
  return data;
}

export const api = {
  login: async (email, password) => {
    // OAuth2 password flow expects form-encoded fields named username/password.
    const body = new URLSearchParams({ username: email, password });
    const response = await fetch(`${BASE}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    });
    if (!response.ok) throw new Error("Incorrect email or password");
    const data = await response.json();
    setToken(data.access_token);
    return data;
  },

  register: async (email, name, password) => {
    const data = await request("/auth/register", {
      method: "POST",
      json: { email, name, password },
    });
    setToken(data.access_token);
    return data;
  },

  me: () => request("/auth/me"),
  categories: () => request("/categories"),
  teams: () => request("/teams"),
  agents: () => request("/agents"),

  /** Returns { items, total } — total is the full match count, not the page. */
  tickets: (query = "") => request(`/tickets${query}`, { withTotal: true }),
  ticket: (id) => request(`/tickets/${id}`),

  createTicket: (form) => request("/tickets", { method: "POST", form }),
  addMessage: (id, form) =>
    request(`/tickets/${id}/messages`, { method: "POST", form }),

  triage: (id, payload) =>
    request(`/tickets/${id}/triage`, { method: "PATCH", json: payload }),
  assign: (id, assigneeId) =>
    request(`/tickets/${id}/assign`, {
      method: "PATCH",
      json: { assignee_id: assigneeId },
    }),
  setStatus: (id, status, note) =>
    request(`/tickets/${id}/status`, {
      method: "PATCH",
      json: { status, note },
    }),

  attachmentUrl: (ticketId, attachmentId) =>
    `${BASE}/tickets/${ticketId}/attachments/${attachmentId}`,
};

/** Attachments need the auth header, so fetch as a blob and hand it to the browser. */
export async function downloadAttachment(ticketId, attachment) {
  const response = await fetch(api.attachmentUrl(ticketId, attachment.id), {
    headers: { Authorization: `Bearer ${getToken()}` },
  });
  if (!response.ok) throw new Error("Could not download that file");
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = attachment.filename;
  link.click();
  URL.revokeObjectURL(url);
}
