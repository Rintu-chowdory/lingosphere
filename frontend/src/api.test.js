import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, api, errorMessage, getToken, setToken } from "./api";

function mockFetch(response) {
  const spy = vi.fn().mockResolvedValue({
    ok: response.status >= 200 && response.status < 300,
    status: response.status,
    text: async () => (response.body === undefined ? "" : JSON.stringify(response.body)),
  });
  globalThis.fetch = spy;
  return spy;
}

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("errorMessage", () => {
  it("uses a plain string detail", () => {
    expect(errorMessage({ detail: "Invalid credentials" }, 401)).toBe("Invalid credentials");
  });

  it("flattens validation errors", () => {
    const body = { detail: [{ loc: ["body", "password"], msg: "too short" }, { loc: ["body", "email"], msg: "invalid" }] };
    expect(errorMessage(body, 422)).toBe("password: too short; email: invalid");
  });

  it("has sensible fallbacks", () => {
    expect(errorMessage(null, 429)).toMatch(/Too many requests/);
    expect(errorMessage(null, 401)).toMatch(/sign in/);
    expect(errorMessage(null, 500)).toMatch(/server/);
    expect(errorMessage(null, 418)).toBe("Request failed (418)");
  });
});

describe("token storage", () => {
  it("stores and clears the token", () => {
    setToken("abc");
    expect(getToken()).toBe("abc");
    setToken(null);
    expect(getToken()).toBeNull();
  });
});

describe("api client", () => {
  it("attaches the bearer token", async () => {
    setToken("secret-token");
    const spy = mockFetch({ status: 200, body: { id: 1 } });
    await api.me();
    const [, options] = spy.mock.calls[0];
    expect(options.headers.Authorization).toBe("Bearer secret-token");
  });

  it("serialises query parameters and drops empty values", async () => {
    const spy = mockFetch({ status: 200, body: [] });
    await api.courses({ language: "ja", level: "", q: undefined });
    expect(spy.mock.calls[0][0]).toBe("/api/courses?language=ja");
  });

  it("posts JSON bodies", async () => {
    const spy = mockFetch({ status: 201, body: { id: 7 } });
    await api.createPost({ content: "hi", tag: "general", language_code: "" });
    const [url, options] = spy.mock.calls[0];
    expect(url).toBe("/api/community/posts");
    expect(options.method).toBe("POST");
    expect(JSON.parse(options.body)).toEqual({ content: "hi", tag: "general", language_code: "" });
  });

  it("throws ApiError with the server detail", async () => {
    mockFetch({ status: 400, body: { detail: "Missing answer." } });
    await expect(api.attempt({ item_id: 1 })).rejects.toBeInstanceOf(ApiError);
    await expect(api.attempt({ item_id: 1 })).rejects.toThrow("Missing answer.");
  });

  it("clears the token on 401 from a protected route", async () => {
    setToken("stale");
    mockFetch({ status: 401, body: { detail: "Invalid token" } });
    await expect(api.dashboard()).rejects.toThrow("Invalid token");
    expect(getToken()).toBeNull();
  });

  it("keeps the token when login itself fails", async () => {
    setToken("existing");
    mockFetch({ status: 401, body: { detail: "Invalid credentials" } });
    await expect(api.login({ identifier: "a", password: "b" })).rejects.toThrow();
    expect(getToken()).toBe("existing");
  });

  it("reports network failures as ApiError", async () => {
    globalThis.fetch = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(api.me()).rejects.toThrow(/Network error/);
  });
});
