// * ==============================================================================
// *                  API: Dedicated Admin Console Client
// * ==============================================================================
// ? از توکن مستقل (exam_grader_admin_token) استفاده می‌کند تا نشست پنل مدیریت
// ? کاملاً از نشست کاربران عادی جدا باشد.

import { API_BASE_URL, ApiError, setStoredAuthToken } from "./client";
import type { UserProfile } from "@/types/domain";

export const ADMIN_TOKEN_STORAGE_KEY = "exam_grader_admin_token";
export const IMPERSONATION_META_KEY = "exam_grader_imp_meta";

export interface ImpersonationMeta {
  adminUsername: string;
  targetUsername: string;
  targetFullName: string;
  targetRole: string;
}

export function getStoredAdminToken(): string | null {
  try {
    return localStorage.getItem(ADMIN_TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredAdminToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(ADMIN_TOKEN_STORAGE_KEY, token);
    else localStorage.removeItem(ADMIN_TOKEN_STORAGE_KEY);
  } catch {
    // ignore storage errors
  }
}

export function getImpersonationMeta(): ImpersonationMeta | null {
  try {
    const raw = localStorage.getItem(IMPERSONATION_META_KEY);
    return raw ? (JSON.parse(raw) as ImpersonationMeta) : null;
  } catch {
    return null;
  }
}

export function startImpersonationSession(token: string, meta: ImpersonationMeta): void {
  setStoredAuthToken(token);
  try {
    localStorage.setItem(IMPERSONATION_META_KEY, JSON.stringify(meta));
  } catch {
    // ignore storage errors
  }
}

export function exitImpersonationSession(): void {
  setStoredAuthToken(null);
  try {
    localStorage.removeItem(IMPERSONATION_META_KEY);
  } catch {
    // ignore storage errors
  }
}

async function adminRequest<T>(
  path: string,
  options: { method?: string; body?: unknown; params?: Record<string, string | undefined> } = {}
): Promise<T> {
  const url = new URL(API_BASE_URL + path);
  if (options.params) {
    for (const [k, v] of Object.entries(options.params)) {
      if (v !== undefined && v !== "") url.searchParams.set(k, v);
    }
  }
  const headers: Record<string, string> = {};
  const token = getStoredAdminToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.body !== undefined) headers["Content-Type"] = "application/json";

  const resp = await fetch(url.toString(), {
    method: options.method ?? "GET",
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  });
  if (resp.status === 204) return undefined as T;
  if (!resp.ok) {
    let detail = `خطای درخواست (${resp.status})`;
    try {
      const data = await resp.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      // ignore non-json error
    }
    throw new ApiError(resp.status, detail);
  }
  return (await resp.json()) as T;
}

export interface AdminTokenResponse {
  access_token: string;
  token_type: string;
  admin_role: "admin" | "super_admin";
  expires_in_minutes: number;
  user: UserProfile;
}

export interface AdminOverview {
  total_users: number;
  teachers_count: number;
  students_count: number;
  admins_count: number;
  super_admins_count: number;
  suspended_count: number;
  exams_count: number;
  classes_count: number;
  graded_results_count: number;
  needs_review_count: number;
  plans_summary: Array<{
    id: string;
    label_fa: string;
    monthly_price_toman: number;
    users_count: number;
  }>;
}

export interface AdminPlan {
  id: string;
  label_fa: string;
  subtitle_fa: string;
  monthly_price_toman: number;
  yearly_price_toman: number;
  max_classes: number | null;
  max_students: number | null;
  max_active_exams: number | null;
  monthly_ai_questions: number | null;
  is_featured: boolean;
  updated_at?: string | null;
  updated_by?: string | null;
}

export interface AdminSetting {
  key: string;
  value: Record<string, unknown>;
  description: string;
  updated_at?: string | null;
  updated_by?: string | null;
}

export interface AdminAuditLog {
  id: string;
  actor_id: string;
  actor_username: string;
  actor_role: string;
  action: string;
  target_type: string;
  target_id: string | null;
  reason: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export const adminApi = {
  login: (identifier: string, password: string) =>
    adminRequest<AdminTokenResponse>("/admin/auth/login", {
      method: "POST",
      body: { identifier, password },
    }),

  me: () => adminRequest<UserProfile & { admin_role: "admin" | "super_admin" }>("/admin/auth/me"),

  overview: () => adminRequest<AdminOverview>("/admin/overview"),

  listUsers: (params?: { q?: string; role?: string; plan?: string; suspended?: string }) =>
    adminRequest<Array<UserProfile & { admin_role?: string | null; is_suspended?: boolean }>>(
      "/admin/users",
      { params }
    ),

  impersonate: (userId: string, reason: string) =>
    adminRequest<{
      access_token: string;
      expires_in_minutes: number;
      target_user: UserProfile;
      impersonated_by: string;
    }>(`/admin/users/${userId}/impersonate`, { method: "POST", body: { reason } }),

  revokeSessions: (userId: string) =>
    adminRequest<void>(`/admin/users/${userId}/revoke-sessions`, { method: "POST" }),

  updateStatus: (userId: string, is_suspended: boolean, reason: string) =>
    adminRequest<UserProfile>(`/admin/users/${userId}/status`, {
      method: "PATCH",
      body: { is_suspended, reason },
    }),

  updateUserPlan: (userId: string, plan: string, days: number, reason: string) =>
    adminRequest<UserProfile>(`/admin/users/${userId}/plan`, {
      method: "PATCH",
      body: { plan, days, reason },
    }),

  updateAdminRole: (userId: string, admin_role: "admin" | "super_admin" | null, reason: string) =>
    adminRequest<UserProfile>(`/admin/users/${userId}/admin-role`, {
      method: "PATCH",
      body: { admin_role, reason },
    }),

  resetPassword: (userId: string, new_password: string, reason: string) =>
    adminRequest<void>(`/admin/users/${userId}/reset-password`, {
      method: "POST",
      body: { new_password, reason },
    }),

  listPlans: () => adminRequest<AdminPlan[]>("/admin/plans"),

  updatePlan: (planId: string, body: Record<string, unknown>) =>
    adminRequest<AdminPlan>(`/admin/plans/${planId}`, { method: "PATCH", body }),

  listSettings: () => adminRequest<AdminSetting[]>("/admin/settings"),

  updateSetting: (key: string, value: Record<string, unknown>) =>
    adminRequest<AdminSetting>(`/admin/settings/${key}`, { method: "PATCH", body: { value } }),

  listAuditLogs: (action?: string) =>
    adminRequest<AdminAuditLog[]>("/admin/audit-logs", { params: { action } }),
};
