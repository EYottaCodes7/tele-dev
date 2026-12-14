"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "./api";

export type Me = { id: number; username: string; email: string | null; role: string; onboarded: boolean };

type AuthCtx = {
  me: Me | null;
  ready: boolean;
  unread: number;
  login: (identifier: string, password: string) => Promise<void>;
  register: (data: { email: string; username: string; password: string; display_name?: string }) => Promise<void>;
  loginWithTelegram: (payload: Record<string, unknown>) => Promise<void>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<void>;
  refreshUnread: () => Promise<void>;
};

const Ctx = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [ready, setReady] = useState(false);
  const [unread, setUnread] = useState(0);

  const refreshUnread = useCallback(async () => {
    try {
      setUnread((await api<{ count: number }>("/notifications/unread-count")).count);
    } catch {
      setUnread(0); // non-critical
    }
  }, []);

  const refreshMe = useCallback(async () => {
    try {
      const { user } = await api<{ user: Me | null }>("/auth/session");
      setMe(user);
      if (user) refreshUnread();
      else setUnread(0);
    } catch {
      setMe(null); // server unreachable: show the signed-out UI; pages show their own errors
    }
    setReady(true);
  }, [refreshUnread]);

  useEffect(() => {
    refreshMe();
  }, [refreshMe]);

  const login = async (identifier: string, password: string) => {
    await api("/auth/login", { method: "POST", body: { identifier, password } });
    await refreshMe();
  };
  const register: AuthCtx["register"] = async (data) => {
    await api("/auth/register", { method: "POST", body: data });
    await refreshMe();
  };
  const loginWithTelegram: AuthCtx["loginWithTelegram"] = async (payload) => {
    await api("/auth/telegram", { method: "POST", body: payload });
    await refreshMe();
  };
  const logout = async () => {
    try {
      await api("/auth/logout", { method: "POST" });
    } finally {
      setMe(null);
      setUnread(0);
    }
  };

  return (
    <Ctx.Provider value={{ me, ready, unread, login, register, loginWithTelegram, logout, refreshMe, refreshUnread }}>{children}</Ctx.Provider>
  );
}

export function useAuth() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useAuth must be used inside AuthProvider");
  return c;
}
