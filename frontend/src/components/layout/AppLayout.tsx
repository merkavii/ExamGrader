// * ==============================================================================
// *                              AppLayout
// * ==============================================================================
// ? قالب اصلی همه صفحه‌ها: Sidebar ثابت + Header بالا + محتوای صفحه فعلی
// ? (از طریق <Outlet /> مسیرهای React Router). فقط اینجا Layout تعریف شده -
// ? هیچ صفحه‌ای دوباره Sidebar/Header نمی‌سازد.

import { NavLink, Outlet } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { exitImpersonationSession, getImpersonationMeta } from "@/api/admin";
import { useAuth } from "@/contexts/AuthContext";
import { useIncomingConnectionCount } from "@/hooks/useConnections";
import { useDashboardStats } from "@/hooks/useDashboardStats";
import { cn } from "@/lib/utils";
import { Header } from "./Header";
import { Sidebar } from "./Sidebar";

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

  return (
    <div className="flex min-h-screen overflow-x-hidden">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        پرش به محتوای اصلی
      </a>
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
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
          <Outlet />
        </main>
      </div>
    </div>
  );
}
