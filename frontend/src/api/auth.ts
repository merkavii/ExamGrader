// * ==============================================================================
// *                          API: Auth & Profiles
// * ==============================================================================

import { apiRequest } from "./client";
import type { AuthTokenResponse, UserProfile, UserRole } from "@/types/domain";
import type { LoginRequest, ProfileUpdateRequest, RegisterRequest } from "@/types/requests";

export const authApi = {
  register: (payload: RegisterRequest) =>
    apiRequest<AuthTokenResponse>("/auth/register", { method: "POST", body: payload }),

  login: (payload: LoginRequest) =>
    apiRequest<AuthTokenResponse>("/auth/login", { method: "POST", body: payload }),

  logout: () => apiRequest<void>("/auth/logout", { method: "POST" }),

  me: () => apiRequest<UserProfile>("/auth/me"),

  updateProfile: (payload: ProfileUpdateRequest) =>
    apiRequest<UserProfile>("/auth/me", { method: "PATCH", body: payload }),

  searchUsers: (q: string, role?: UserRole) =>
    apiRequest<UserProfile[]>("/users/search", {
      params: { q: q || undefined, role },
    }),
};
