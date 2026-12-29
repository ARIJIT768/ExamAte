import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, clearTokens, getAccessToken, setTokens } from "../lib/api";
import { hydrateStorage } from "../lib/storage";
import type { User } from "../types";

interface RegisterData {
  email: string;
  full_name: string;
  password: string;
  confirm_password: string;
  university?: string | null;
  regulation?: string | null;
  college?: string | null;
  college_name: string;
  course?: string | null;
  current_semester?: string | null;
  enrollment_id?: string;
  dpdp_consent_accepted: boolean;
  is_adult_attested: boolean;
  privacy_notice_version?: string;
}

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: RegisterData) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function extractTokens(res: {
  access?: string;
  refresh?: string;
  tokens?: { access: string; refresh: string };
}) {
  const access = res.access || res.tokens?.access;
  const refresh = res.refresh || res.tokens?.refresh;
  if (!access || !refresh) {
    throw new Error("Authentication tokens missing in server response");
  }
  return { access, refresh };
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshProfile = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const profile = await api.getProfile();
      setUser(profile);
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void (async () => {
      await hydrateStorage();
      await refreshProfile();
    })();
  }, [refreshProfile]);

  const login = async (email: string, password: string) => {
    const res = await api.login(email, password);
    const { access, refresh } = extractTokens(res);
    setTokens(access, refresh);
    setUser(res.user);
  };

  const register = async (data: RegisterData) => {
    const res = await api.register(data);
    const { access, refresh } = extractTokens(res);
    setTokens(access, refresh);
    setUser(res.user);
  };

  const logout = async () => {
    await api.logout();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshProfile }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
