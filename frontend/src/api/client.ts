// * ==============================================================================
// *                              API Client
// * ==============================================================================
// ? تنها نقطه‌ای که در کل Frontend مستقیماً fetch می‌زند و آدرس Backend را
// ? می‌داند. همه فایل‌های api/*.ts دیگر فقط از request() اینجا استفاده می‌کنند.
//
// ! هیچ کامپوننتی نباید مستقیماً fetch بزند یا آدرس API را Hardcode کند - این
// ! دقیقاً همان قانونی است که در بخش ششم خواسته شده بود.

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
export const AUTH_TOKEN_STORAGE_KEY = "exam_grader_auth_token";

export function getStoredAuthToken(): string | null {
  try {
    return localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredAuthToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string
  ) {
    super(detail);
    this.name = "ApiError";
  }
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  params?: Record<string, string | undefined>;
}

function buildAuthHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra ?? {}) };
  const token = getStoredAuthToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  return headers;
}

export async function apiRequest<TResponse>(
  path: string,
  options: RequestOptions = {}
): Promise<TResponse> {
  const url = buildUrl(path, options.params);
  const headers = buildAuthHeaders(
    options.body ? { "Content-Type": "application/json" } : undefined
  );
  const response = await fetch(url, {
    method: options.method ?? "GET",
    headers: Object.keys(headers).length > 0 ? headers : undefined,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  return handleResponse<TResponse>(response);
}

// ? برای آپلود فایل (مثلاً عکس برگه پاسخ) - عمداً یک تابع جدا از apiRequest
// ? است چون FormData را هرگز نباید JSON.stringify کرد و Content-Type را هم
// ! نباید دستی گذاشت (مرورگر خودش boundary درست را برای multipart می‌سازد؛
// ! ست‌کردن دستی Content-Type اینجا باعث خراب‌شدن درخواست می‌شود).
export async function apiUpload<TResponse>(
  path: string,
  formData: FormData
): Promise<TResponse> {
  const headers = buildAuthHeaders();
  const response = await fetch(buildUrl(path), {
    method: "POST",
    headers: Object.keys(headers).length > 0 ? headers : undefined,
    body: formData,
  });
  return handleResponse<TResponse>(response);
}

// ? دانلود فایل‌های نیازمند احراز هویت (CSV / PNG / ZIP / PDF) با ارسال هدر Authorization
export async function apiDownloadBlob(
  urlOrPath: string,
  fallbackFilename: string
): Promise<void> {
  const fullUrl = urlOrPath.startsWith("http") ? urlOrPath : buildUrl(urlOrPath);
  const headers = buildAuthHeaders();
  const response = await fetch(fullUrl, {
    method: "GET",
    headers: Object.keys(headers).length > 0 ? headers : undefined,
  });
  if (!response.ok) {
    let detail = `خطای دانلود فایل (${response.status})`;
    try {
      const errData = await response.json();
      if (typeof errData?.detail === "string") detail = errData.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(response.status, detail);
  }
  const disposition = response.headers.get("content-disposition") || "";
  const match = disposition.match(/filename\*?=(?:UTF-8'')?["']?([^"';]+)["']?/i);
  const filename = match ? decodeURIComponent(match[1]) : fallbackFilename;

  const blob = await response.blob();
  const blobUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}

function buildUrl(path: string, params?: Record<string, string | undefined>): string {
  const url = new URL(API_BASE_URL + path);
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined) url.searchParams.set(key, value);
    }
  }
  return url.toString();
}

async function handleResponse<TResponse>(response: Response): Promise<TResponse> {
  if (!response.ok) {
    // ? FastAPI خطاهای HTTPException را به شکل {"detail": "..."} برمی‌گرداند
    // ? و خطاهای Validation را به شکل {"detail": [...]}. هر دو حالت را می‌گیریم.
    let detail = `خطای ${response.status}`;
    try {
      const errorBody = await response.json();
      if (typeof errorBody.detail === "string") {
        detail = errorBody.detail;
      } else if (Array.isArray(errorBody.detail)) {
        detail = errorBody.detail.map((e: { msg?: string }) => e.msg).join("، ");
      }
    } catch {
      // ! بدنه پاسخ JSON نبود - همان پیام پیش‌فرض بالا استفاده می‌شود
    }
    throw new ApiError(response.status, detail);
  }

  // ? برخی endpoint ها (مثلاً در آینده) ممکن است بدنه خالی برگردانند
  if (response.status === 204) return undefined as TResponse;
  return response.json() as Promise<TResponse>;
}
