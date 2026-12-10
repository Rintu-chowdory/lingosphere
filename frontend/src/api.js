const BASE = "/api";
const TOKEN_KEY = "lingo_token";
const REQUEST_TIMEOUT_MS = 20000;

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

/** Turn FastAPI's error payloads (string or validation array) into one sentence. */
export function errorMessage(data, status) {
  if (data && typeof data === "object" && "detail" in data) {
    const detail = data.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const parts = detail
        .map((item) => {
          if (typeof item === "string") return item;
          const field = Array.isArray(item.loc) ? item.loc.filter((part) => part !== "body").join(".") : "";
          return field ? `${field}: ${item.msg}` : item.msg;
        })
        .filter(Boolean);
      if (parts.length) return parts.join("; ");
    }
  }
  if (status === 429) return "Too many requests. Give it a minute and try again.";
  if (status === 401) return "Please sign in again.";
  if (status >= 500) return "The server had a problem. Please try again.";
  return `Request failed (${status})`;
}

async function request(method, path, body) {
  const headers = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let res;
  try {
    res = await fetch(BASE + path, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: typeof AbortSignal !== "undefined" && AbortSignal.timeout ? AbortSignal.timeout(REQUEST_TIMEOUT_MS) : undefined,
    });
  } catch (cause) {
    const offline = typeof navigator !== "undefined" && navigator.onLine === false;
    throw new ApiError(offline ? "You're offline. Reconnect and try again." : "Network error. Please try again.", 0, cause);
  }

  let data = null;
  const text = await res.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (!res.ok) {
    if (res.status === 401 && path !== "/auth/login" && path !== "/auth/register") setToken(null);
    throw new ApiError(errorMessage(data, res.status), res.status, data);
  }
  return data;
}

const get = (path) => request("GET", path);
const post = (path, body) => request("POST", path, body);
const patch = (path, body) => request("PATCH", path, body);
const del = (path, body) => request("DELETE", path, body);

function query(params) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params || {})) {
    if (value !== undefined && value !== null && value !== "") search.set(key, value);
  }
  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

export const api = {
  // auth
  register: (payload) => post("/auth/register", payload),
  login: (payload) => post("/auth/login", payload),
  me: () => get("/auth/me"),
  updateMe: (payload) => patch("/auth/me", payload),
  deleteAccount: (password) => del("/auth/me", { password }),
  // catalog
  languages: () => get("/languages"),
  courses: (params = {}) => get(`/courses${query(params)}`),
  course: (id) => get(`/courses/${id}`),
  lesson: (id) => get(`/lessons/${id}`),
  enrollments: () => get("/enrollments"),
  enroll: (payload) => post("/enrollments", payload),
  unenroll: (languageId) => del(`/enrollments/${languageId}`),
  // learning
  attempt: (payload) => post("/learning/attempt", payload),
  completeLesson: (lessonId, score) => post(`/learning/lessons/${lessonId}/complete`, { score }),
  review: (limit = 20) => get(`/learning/review${query({ limit })}`),
  // progress
  dashboard: () => get("/progress/dashboard"),
  courseProgress: () => get("/progress/courses"),
  recommendations: () => get("/recommendations"),
  // community
  posts: (params = {}) => get(`/community/posts${query(params)}`),
  createPost: (payload) => post("/community/posts", payload),
  updatePost: (id, content) => patch(`/community/posts/${id}`, { content }),
  deletePost: (id) => del(`/community/posts/${id}`),
  likePost: (id) => post(`/community/posts/${id}/like`),
  addComment: (id, content) => post(`/community/posts/${id}/comments`, { content }),
  achievements: () => get("/community/achievements"),
  leaderboard: (params = {}) => get(`/community/leaderboard${query(params)}`),
};
