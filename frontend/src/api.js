const BASE = "/api";
const TOKEN_KEY = "lingo_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request(method, path, body) {
  const headers = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(BASE + path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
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
    const detail = data && data.detail ? data.detail : `Request failed (${res.status})`;
    const err = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    err.status = res.status;
    throw err;
  }
  return data;
}

const get = (p) => request("GET", p);
const post = (p, b) => request("POST", p, b);
const patch = (p, b) => request("PATCH", p, b);

export const api = {
  // auth
  register: (payload) => post("/auth/register", payload),
  login: (payload) => post("/auth/login", payload),
  me: () => get("/auth/me"),
  updateMe: (payload) => patch("/auth/me", payload),
  // catalog
  languages: () => get("/languages"),
  courses: (params = {}) => {
    const q = new URLSearchParams(params).toString();
    return get("/courses" + (q ? `?${q}` : ""));
  },
  course: (id) => get(`/courses/${id}`),
  lesson: (id) => get(`/lessons/${id}`),
  enrollments: () => get("/enrollments"),
  enroll: (languageId, opts = {}) => {
    const q = new URLSearchParams({ language_id: languageId, ...opts }).toString();
    return post(`/enrollments?${q}`);
  },
  // learning
  attempt: (payload) => post("/learning/attempt", payload),
  completeLesson: (lessonId, score) => post(`/learning/lessons/${lessonId}/complete`, { score }),
  // progress
  dashboard: () => get("/progress/dashboard"),
  courseProgress: () => get("/progress/courses"),
  recommendations: () => get("/recommendations"),
  // community
  posts: (params = {}) => {
    const q = new URLSearchParams(params).toString();
    return get("/community/posts" + (q ? `?${q}` : ""));
  },
  createPost: (payload) => post("/community/posts", payload),
  likePost: (id) => post(`/community/posts/${id}/like`),
  addComment: (id, content) => post(`/community/posts/${id}/comments`, { content }),
  achievements: () => get("/community/achievements"),
  leaderboard: () => get("/community/leaderboard"),
};
