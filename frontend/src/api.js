// Thin wrapper around fetch for the StockLookup API.
// All requests go to /api, which Vite (dev) or nginx (Docker) forwards to the backend.

const TOKEN_KEY = "stocklookup.token";
const USER_KEY = "stocklookup.user";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export const session = {
  get token() {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  get username() {
    try {
      return localStorage.getItem(USER_KEY);
    } catch {
      return null;
    }
  },
  save(token, username) {
    try {
      localStorage.setItem(TOKEN_KEY, token);
      localStorage.setItem(USER_KEY, username);
    } catch {
      /* storage unavailable (private mode) - session lasts until reload */
    }
  },
  clear() {
    try {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    } catch {
      /* ignore */
    }
  },
};

function errorMessage(body, status) {
  if (!body) return `Request failed (${status})`;
  if (typeof body.detail === "string") return body.detail;
  // FastAPI validation errors: [{loc, msg}, ...]
  if (Array.isArray(body.detail) && body.detail.length) {
    return body.detail.map((d) => d.msg.replace(/^Value error, /, "")).join(". ");
  }
  return `Request failed (${status})`;
}

export async function request(path, { method = "GET", body, auth = false } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = session.token;
  if (token && (auth || method !== "GET" || path.startsWith("/api/favorites"))) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running?", 0);
  }

  if (response.status === 204) return null;
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    if (response.status === 401 && token) {
      session.clear();
      window.dispatchEvent(new Event("stocklookup:logout"));
    }
    throw new ApiError(errorMessage(data, response.status), response.status);
  }
  return data;
}

const enc = encodeURIComponent;

export const api = {
  register: (username, password) =>
    request("/api/auth/register", { method: "POST", body: { username, password } }),
  login: (username, password) =>
    request("/api/auth/login", { method: "POST", body: { username, password } }),
  me: () => request("/api/auth/me", { auth: true }),

  getStock: (ticker) => request(`/api/stocks/${enc(ticker)}`),
  getInsights: (ticker) => request(`/api/stocks/${enc(ticker)}/insights`),
  getNews: (ticker, limit = 10) => request(`/api/stocks/${enc(ticker)}/news?limit=${limit}`),

  listFavorites: ({ sector, industry } = {}) => {
    const params = new URLSearchParams();
    if (sector) params.set("sector", sector);
    if (industry) params.set("industry", industry);
    const qs = params.toString();
    return request(`/api/favorites${qs ? `?${qs}` : ""}`);
  },
  favoriteStatus: (ticker) => request(`/api/favorites/${enc(ticker)}`),
  addFavorite: (ticker) => request("/api/favorites", { method: "POST", body: { ticker } }),
  removeFavorite: (ticker) => request(`/api/favorites/${enc(ticker)}`, { method: "DELETE" }),
};
