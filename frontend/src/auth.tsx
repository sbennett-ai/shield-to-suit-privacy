import React, { createContext, useContext, useEffect, useState } from "react";
import { api, getStoredUser, setAuthToken, setStoredUser } from "./api";
import { registerForPushAsync } from "./notifications";

type User = {
  id: string;
  email: string;
  full_name: string;
  is_admin: boolean;
  is_premium: boolean;
  is_founder: boolean;
  founder_position?: number | null;
  is_recruiter: boolean;
  jobs_tailored: number;
  free_jobs_left: number;
  language?: string;
  email_digest_opt_in?: boolean;
  created_at: string;
};

type AuthCtx = {
  user: User | null;
  loading: boolean;
  signup: (email: string, password: string, full_name: string) => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
};

const Ctx = createContext<AuthCtx>({} as AuthCtx);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      const u = await getStoredUser();
      if (u) {
        setUser(u);
        try {
          const me = await api.get("/auth/me");
          setUser(me.data);
          await setStoredUser(me.data);
        } catch {
          await setAuthToken(null);
          await setStoredUser(null);
          setUser(null);
        }
      }
      setLoading(false);
    })();
  }, []);

  const signup = async (email: string, password: string, full_name: string) => {
    const res = await api.post("/auth/signup", { email, password, full_name });
    await setAuthToken(res.data.access_token);
    await setStoredUser(res.data.user);
    setUser(res.data.user);
    registerForPushAsync().catch(() => null);
  };

  const login = async (email: string, password: string) => {
    const res = await api.post("/auth/login", { email, password });
    await setAuthToken(res.data.access_token);
    await setStoredUser(res.data.user);
    setUser(res.data.user);
    registerForPushAsync().catch(() => null);
  };

  const logout = async () => {
    await setAuthToken(null);
    await setStoredUser(null);
    setUser(null);
  };

  const refreshUser = async () => {
    try {
      const me = await api.get("/auth/me");
      setUser(me.data);
      await setStoredUser(me.data);
    } catch {
      // ignore
    }
  };

  return <Ctx.Provider value={{ user, loading, signup, login, logout, refreshUser }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
