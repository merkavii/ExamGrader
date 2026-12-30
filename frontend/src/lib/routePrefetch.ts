// * ==============================================================================
// *                  Lazy Route Prefetcher (Fast Mobile Nav)
// * ==============================================================================

const ROUTE_LOADERS: Record<string, () => Promise<unknown>> = {
  "/": () => import("@/pages/DashboardPage"),
  "/classes": () => import("@/pages/ClassesListPage"),
  "/students": () => import("@/pages/StudentsListPage"),
  "/exams": () => import("@/pages/ExamsListPage"),
  "/question-bank": () => import("@/pages/QuestionBankPage"),
  "/review-queue": () => import("@/pages/ReviewQueuePage"),
  "/connections": () => import("@/pages/ConnectionsPage"),
  "/subscription": () => import("@/pages/TeacherSubscriptionPage"),
  "/profile": () => import("@/pages/ProfilePage"),
  "/settings": () => import("@/pages/SettingsPage"),
  "/student": () => import("@/pages/StudentDashboardPage"),
  "/student/exams": () => import("@/pages/StudentExamsPage"),
  "/student/history": () => import("@/pages/StudentHistoryPage"),
};

const prefetched = new Set<string>();

export function prefetchRoute(path: string): void {
  if (prefetched.has(path)) return;
  const loader = ROUTE_LOADERS[path];
  if (!loader) return;
  prefetched.add(path);
  void loader().catch(() => {
    prefetched.delete(path);
  });
}

export function prefetchCoreRoutes(role: "teacher" | "student"): void {
  const targets =
    role === "student"
      ? ["/student", "/student/exams", "/student/history", "/connections"]
      : ["/", "/exams", "/classes", "/students", "/review-queue", "/subscription"];

  const run = () => {
    targets.forEach((p, idx) => {
      window.setTimeout(() => prefetchRoute(p), idx * 120);
    });
  };

  if (typeof window === "undefined") return;
  const win = window as Window & { requestIdleCallback?: (cb: () => void) => number };
  if (typeof win.requestIdleCallback === "function") {
    win.requestIdleCallback(run);
  } else {
    win.setTimeout(run, 400);
  }
}
