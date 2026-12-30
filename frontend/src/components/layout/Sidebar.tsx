// * ==============================================================================
// *                              Sidebar
// * ==============================================================================
// ? ساختار کلی از shadcn-admin الهام گرفته شده (Sidebar ثابت سمت راست در RTL،
// ? آیتم‌های فعال Highlight شده) اما با هویت اختصاصی: آیکون و رنگ متفاوت،
// ? بدون آیتم‌های غیرمرتبط (Mail/Chat/Calendar که در پنل‌های عمومی هست).

import { NavLink } from "react-router-dom";
import {
  BookOpenCheck,
  Crown,
  GraduationCap,
  History,
  LayoutDashboard,
  Library,
  Link2,
  ListChecks,
  School,
  Settings,
  UserCircle,
  Users,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useIncomingConnectionCount } from "@/hooks/useConnections";
import { useDashboardStats, useServicesHealth } from "@/hooks/useDashboardStats";
import { formatFaNumber } from "@/lib/formatNumber";
import { prefetchRoute } from "@/lib/routePrefetch";
import { cn } from "@/lib/utils";

const TEACHER_NAV_ITEMS = [
  { to: "/", label: "داشبورد", icon: LayoutDashboard, end: true },
  { to: "/classes", label: "کلاس‌ها", icon: School },
  { to: "/students", label: "دانش‌آموزان", icon: Users },
  { to: "/exams", label: "آزمون‌ها", icon: GraduationCap },
  { to: "/question-bank", label: "بانک سؤال", icon: Library },
  { to: "/review-queue", label: "صف بازبینی", icon: ListChecks },
  { to: "/connections", label: "ارتباط با دانش‌آموزان", icon: Link2 },
  { to: "/subscription", label: "اشتراک و ارتقا", icon: Crown },
  { to: "/profile", label: "پروفایل من", icon: UserCircle },
  { to: "/settings", label: "تنظیمات", icon: Settings },
];

const STUDENT_NAV_ITEMS = [
  { to: "/student", label: "پنل دانش‌آموز", icon: LayoutDashboard, end: true },
  { to: "/student/exams", label: "آزمون‌های من", icon: BookOpenCheck },
  { to: "/student/history", label: "تاریخچه آزمون‌ها", icon: History },
  { to: "/connections", label: "معلمان و ارتباطات", icon: Link2 },
  { to: "/profile", label: "پروفایل من", icon: UserCircle },
  { to: "/settings", label: "تنظیمات", icon: Settings },
];

export function Sidebar() {
  const { user } = useAuth();
  const isTeacher = user?.role !== "student";
  const { data: health } = useServicesHealth();
  const { data: summary } = useDashboardStats(isTeacher);
  const reviewCount = isTeacher ? summary?.needs_review_count ?? 0 : 0;
  const incomingCount = useIncomingConnectionCount(user?.id);
  const navItems = isTeacher ? TEACHER_NAV_ITEMS : STUDENT_NAV_ITEMS;

  return (
    <aside className="hidden w-64 shrink-0 border-e bg-card md:flex md:flex-col">
      <div className="flex h-16 items-center gap-2 border-b px-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
          <GraduationCap className="h-5 w-5" />
        </div>
        <div>
          <p className="text-sm font-bold leading-tight">دستیار تصحیح آزمون</p>
          <p className="text-xs text-muted-foreground">
            {isTeacher ? "پنل معلم" : "پنل دانش‌آموز"}
          </p>
        </div>
      </div>

      <nav aria-label="منوی اصلی" className="flex-1 space-y-1 p-3">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onMouseEnter={() => prefetchRoute(item.to)}
            onPointerDown={() => prefetchRoute(item.to)}
            onTouchStart={() => prefetchRoute(item.to)}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                isActive
                  ? "bg-primary/15 text-primary"
                  : "text-muted-foreground hover:bg-accent hover:text-accent-foreground"
              )
            }
          >
            <item.icon className="h-4 w-4 shrink-0" />
            <span className="truncate">{item.label}</span>
            {item.to === "/connections" && incomingCount > 0 && (
              <span
                className="ms-auto inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-destructive px-1.5 text-[10px] font-bold leading-none text-destructive-foreground"
                title={`${formatFaNumber(incomingCount)} درخواست جدید`}
                aria-label={`${formatFaNumber(incomingCount)} درخواست جدید`}
              >
                {incomingCount > 9 ? "+۹" : formatFaNumber(incomingCount)}
              </span>
            )}
            {item.to === "/review-queue" && reviewCount > 0 && (
              <span
                className="ms-auto inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-warning px-1.5 text-[10px] font-bold leading-none text-warning-foreground"
                title={`${formatFaNumber(reviewCount)} پاسخ نیازمند بازبینی`}
                aria-label={`${formatFaNumber(reviewCount)} پاسخ نیازمند بازبینی`}
              >
                {reviewCount > 99 ? "+۹۹" : formatFaNumber(reviewCount)}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      {isTeacher && (
        <div className="border-t p-3">
          <p className="mb-2 px-1 text-[11px] font-medium text-muted-foreground">
            وضعیت موتورهای پردازش
          </p>
          <div className="flex flex-wrap gap-1.5">
            <span
              className="inline-flex items-center gap-1.5 rounded-full border bg-secondary px-2.5 py-1 text-[11px] text-foreground"
              title={
                health?.tesseract.available
                  ? `Tesseract v${health.tesseract.version ?? ""} (${health.tesseract.configured_language ?? "fas+eng"})`
                  : "Tesseract OCR در دسترس نیست"
              }
            >
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  !health
                    ? "bg-muted-foreground"
                    : health.tesseract.available
                      ? "bg-emerald-500"
                      : "bg-red-500"
                )}
              />
              OCR
            </span>
            <span
              className="inline-flex items-center gap-1.5 rounded-full border bg-secondary px-2.5 py-1 text-[11px] text-foreground"
              title={
                health?.ollama.available && health.ollama.model_ready
                  ? `Ollama آماده (${health.ollama.configured_model})`
                  : health?.ollama.available
                    ? "Ollama متصل اما مدل یافت نشد"
                    : "Ollama در دسترس نیست"
              }
            >
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  !health
                    ? "bg-muted-foreground"
                    : health.ollama.available && health.ollama.model_ready
                      ? "bg-emerald-500"
                      : health.ollama.available
                        ? "bg-amber-500"
                        : "bg-red-500"
                )}
              />
              AI ({health?.ollama.configured_model ?? "Ollama"})
            </span>
          </div>
        </div>
      )}
    </aside>
  );
}
