// * ==============================================================================
// *                              AppLayout
// * ==============================================================================
// ? قالب اصلی همه صفحه‌ها: Sidebar ثابت + Header بالا + محتوای صفحه فعلی
// ? (از طریق <Outlet /> مسیرهای React Router). فقط اینجا Layout تعریف شده -
// ? هیچ صفحه‌ای دوباره Sidebar/Header نمی‌سازد.

import { Suspense, useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Megaphone, ShieldAlert, Wrench, X } from "lucide-react";
import { exitImpersonationSession, getImpersonationMeta } from "@/api/admin";
import { apiRequest } from "@/api/client";
import { RouteProgressBar } from "@/components/common/RouteProgressBar";
import { PageSkeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/contexts/AuthContext";
import { useIncomingConnectionCount } from "@/hooks/useConnections";
import { useDashboardStats } from "@/hooks/useDashboardStats";
import { prefetchCoreRoutes, prefetchRoute } from "@/lib/routePrefetch";
import { cn } from "@/lib/utils";
import { Header } from "./Header";
import { Sidebar } from "./Sidebar";

interface PlatformStatus {
  maintenance_mode: boolean;
  registration_enabled: boolean;
  allow_demo_plan_switching: boolean;
  announcement_banner: {
    enabled: boolean;
    text: string;
  };
}

const TEACHER_MOBILE_LINKS = [
  { to: "/", label: "داشبورد", end: true },
  { to: "/classes", label: "کلاس‌ها" },
  { to: "/students", label: "دانش‌آموزان" },
  { to: "/exams", label: "آزمون‌ها" },
  { to: "/question-bank", label: "بانک سؤال" },
  { to: "/review-queue", label: "بازبینی" },
  { to: "/connections", label: "ارتباطات" },
  { to: "/subscription", label: "اشتراک" },
  { to: "/profile", label: "پروفایل" },
  { to: "/settings", label: "تنظیمات" },
];

const STUDENT_MOBILE_LINKS = [
  { to: "/student", label: "پنل", end: true },
  { to: "/student/exams", label: "آزمون‌ها" },
  { to: "/student/history", label: "تاریخچه" },
  { to: "/connections", label: "معلمان" },
  { to: "/profile", label: "پروفایل" },
  { to: "/settings", label: "تنظیمات" },
];

export function AppLayout() {
  const { user } = useAuth();
  const isTeacher = user?.role !== "student";
  const incomingCount = useIncomingConnectionCount(user?.id);
  const { data: summary } = useDashboardStats(isTeacher);
  const reviewCount = isTeacher ? summary?.needs_review_count ?? 0 : 0;
  const mobileLinks = user?.role === "student" ? STUDENT_MOBILE_LINKS : TEACHER_MOBILE_LINKS;
  const impMeta = getImpersonationMeta();
  const [bannerDismissed, setBannerDismissed] = useState(false);

  const { data: platformStatus } = useQuery({
    queryKey: ["platform", "status"],
    queryFn: () => apiRequest<PlatformStatus>("/platform/status"),
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });

  useEffect(() => {
    prefetchCoreRoutes(isTeacher ? "teacher" : "student");
  }, [isTeacher]);

  const showAnnouncement =
    !bannerDismissed &&
    Boolean(platformStatus?.announcement_banner.enabled) &&
    Boolean(platformStatus?.announcement_banner.text);
  const isAdminUser =
    user?.admin_role === "admin" || user?.admin_role === "super_admin";

  return (
    <div className="flex min-h-screen overflow-x-hidden">
      <RouteProgressBar />
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        پرش به محتوای اصلی
      </a>
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        {platformStatus?.maintenance_mode && isAdminUser && (
          <div className="flex items-center justify-center gap-2 border-b border-warning/40 bg-warning/15 px-4 py-1.5 text-xs font-medium text-warning">
            <Wrench className="h-3.5 w-3.5 shrink-0" />
            حالت تعمیرات فعال است؛ دسترسی کاربران عادی متوقف شده (شما به‌عنوان مدیر دسترسی دارید).
          </div>
        )}
        {showAnnouncement && (
          <div className="flex items-center justify-between gap-2 border-b border-primary/30 bg-primary/10 px-4 py-2 text-xs text-foreground">
            <span className="flex min-w-0 items-center gap-2">
              <Megaphone className="h-4 w-4 shrink-0 text-primary" />
              <span className="break-words">{platformStatus?.announcement_banner.text}</span>
            </span>
            <button
              type="button"
              onClick={() => setBannerDismissed(true)}
              aria-label="بستن اعلان"
              className="rounded p-0.5 text-muted-foreground hover:bg-background/40 hover:text-foreground"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
        {impMeta && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-500/40 bg-amber-500/15 px-4 py-2 text-xs text-amber-200">
            <span className="flex items-center gap-1.5 font-medium">
              <ShieldAlert className="h-4 w-4 shrink-0 text-amber-400" />
              حالت پشتیبانی: وارد حساب <bdi dir="ltr">@{impMeta.targetUsername}</bdi> (توسط{" "}
              <bdi dir="ltr">@{impMeta.adminUsername}</bdi>)
            </span>
            <button
              type="button"
              onClick={() => {
                exitImpersonationSession();
                window.location.href = "/admin";
              }}
              className="rounded-md border border-amber-400/50 bg-amber-500/20 px-2.5 py-1 font-semibold hover:bg-amber-500/30"
            >
              بازگشت به پنل ادمین
            </button>
          </div>
        )}
        <Header />
        <nav
          aria-label="منوی موبایل"
          className="flex gap-1.5 overflow-x-auto border-b bg-card px-3 py-2 md:hidden"
        >
          {mobileLinks.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onTouchStart={() => prefetchRoute(item.to)}
              onPointerDown={() => prefetchRoute(item.to)}
              onMouseEnter={() => prefetchRoute(item.to)}
              className={({ isActive }) =>
                cn(
                  "relative shrink-0 rounded-md px-3 py-1.5 text-xs font-medium",
                  isActive
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-accent"
                )
              }
            >
              {item.label}
              {item.to === "/connections" && incomingCount > 0 && (
                <span
                  className="absolute -end-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-destructive ring-2 ring-card"
                  aria-label="درخواست جدید"
                />
              )}
              {item.to === "/review-queue" && reviewCount > 0 && (
                <span
                  className="absolute -end-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-warning ring-2 ring-card"
                  aria-label="نیازمند بازبینی"
                />
              )}
            </NavLink>
          ))}
        </nav>
        <main id="main-content" className="container min-w-0 flex-1 overflow-x-hidden py-4 sm:py-6">
          {platformStatus?.maintenance_mode && !isAdminUser ? (
            <div className="mx-auto my-12 max-w-md rounded-xl border border-warning/40 bg-card p-6 text-center shadow-sm">
              <Wrench className="mx-auto mb-3 h-10 w-10 text-warning" />
              <h1 className="text-lg font-bold">سامانه موقتاً در حال به‌روزرسانی است</h1>
              <p className="mt-2 text-sm text-muted-foreground">
                لطفاً چند دقیقه دیگر دوباره تلاش کنید. داده‌ها و آزمون‌های شما کاملاً محفوظ هستند.
              </p>
            </div>
          ) : (
            <Suspense fallback={<PageSkeleton label="در حال بارگذاری صفحه..." />}>
              <Outlet />
            </Suspense>
          )}
        </main>
      </div>
    </div>
  );
}
