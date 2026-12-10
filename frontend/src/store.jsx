import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, getToken, setToken } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [reviewDue, setReviewDue] = useState(0);

  const refreshReview = useCallback(async () => {
    if (!getToken()) {
      setReviewDue(0);
      return 0;
    }
    try {
      const queue = await api.review(1);
      setReviewDue(queue?.stats?.due ?? 0);
      return queue?.stats?.due ?? 0;
    } catch {
      return 0;
    }
  }, []);

  const refresh = useCallback(async () => {
    if (!getToken()) {
      setUser(null);
      setReviewDue(0);
      setLoading(false);
      return;
    }
    try {
      const me = await api.me();
      setUser(me);
      refreshReview();
    } catch {
      setToken(null);
      setUser(null);
      setReviewDue(0);
    } finally {
      setLoading(false);
    }
  }, [refreshReview]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = useCallback(
    async (identifier, password) => {
      const res = await api.login({ identifier, password });
      setToken(res.token);
      setUser(res.user);
      refreshReview();
      return res.user;
    },
    [refreshReview]
  );

  const register = useCallback(
    async (payload) => {
      const res = await api.register(payload);
      setToken(res.token);
      setUser(res.user);
      refreshReview();
      return res.user;
    },
    [refreshReview]
  );

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    setReviewDue(0);
  }, []);

  const value = useMemo(
    () => ({ user, setUser, loading, login, register, logout, refresh, reviewDue, setReviewDue, refreshReview }),
    [user, loading, login, register, logout, refresh, reviewDue, refreshReview]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
