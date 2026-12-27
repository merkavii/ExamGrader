// * ==============================================================================
// *                              Auth Context
// * ==============================================================================

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { authApi } from "@/api/auth";
import { getStoredAuthToken, setStoredAuthToken } from "@/api/client";
import type { UserProfile } from "@/types/domain";
import type { LoginRequest, RegisterRequest } from "@/types/requests";

interface AuthContextValue {
  user: UserProfile | null;
  isLoading: boolean;
  login: (payload: LoginRequest) => Promise<UserProfile>;
  register: (payload: RegisterRequest) => Promise<UserProfile>;
  logout: () => void;
  setUserProfile: (profile: UserProfile) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(() => Boolean(getStoredAuthToken()));

  useEffect(() => {
    const token = getStoredAuthToken();
    if (!token) {
      setIsLoading(false);
      return;
    }

    let cancelled = false;
    authApi
      .me()
      .then((profile) => {
        if (!cancelled) setUser(profile);
      })
      .catch(() => {
        if (!cancelled) {
          setStoredAuthToken(null);
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(
    async (payload: LoginRequest) => {
      const response = await authApi.login(payload);
      setStoredAuthToken(response.access_token);
      queryClient.clear();
      setUser(response.user);
      return response.user;
    },
    [queryClient]
  );

  const register = useCallback(
    async (payload: RegisterRequest) => {
      const response = await authApi.register(payload);
      setStoredAuthToken(response.access_token);
      queryClient.clear();
      setUser(response.user);
      return response.user;
    },
    [queryClient]
  );

  const logout = useCallback(() => {
    // ? قبل از پاک کردن توکن محلی، ابطال نشست سمت سرور را ارسال می‌کنیم
    if (getStoredAuthToken()) {
      authApi.logout().catch(() => {
        // ignore network/expiry errors on logout
      });
    }
    setStoredAuthToken(null);
    queryClient.clear();
    setUser(null);
  }, [queryClient]);

  const setUserProfile = useCallback((profile: UserProfile) => {
    setUser(profile);
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, isLoading, login, register, logout, setUserProfile }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
