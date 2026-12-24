import { useEffect, useState, type ReactNode } from 'react';
import { AuthContext } from './context';
import { api, ApiError } from '../api/client';
import type { User } from '../types/api';

const STORAGE_KEY = 'unishare.session';

export function AuthProvider({ children }: { children: ReactNode }) {
  // Per-tab storage keeps the session through refresh, not across new browser sessions.
  const [token, setToken] = useState<string | null>(() => sessionStorage.getItem(STORAGE_KEY));
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(!!token);
  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    api.me(token, controller.signal).then((account) => {
      if (!controller.signal.aborted) setUser(account);
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      setUser(null);
      if (error instanceof ApiError && error.status === 401) {
        sessionStorage.removeItem(STORAGE_KEY);
        setToken(null);
      }
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [token]);

  async function login(email: string, password: string) {
    const result = await api.login(email, password);
    sessionStorage.setItem(STORAGE_KEY, result.token);
    setUser(result.user);
    setToken(result.token);
    setLoading(false);
    return result.user;
  }
  async function logout() {
    if (token) {
      try { await api.logout(token); }
      catch (err) { if (!(err instanceof ApiError && err.status === 401)) throw err; }
    }
    sessionStorage.removeItem(STORAGE_KEY);
    setToken(null);
    setUser(null);
    setLoading(false);
  }
  return <AuthContext.Provider value={{ user, token, loading, login, logout }}>{children}</AuthContext.Provider>;
}

