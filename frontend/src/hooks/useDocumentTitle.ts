// * ==============================================================================
// *                    Dynamic Document Title Hook
// * ==============================================================================

import { useEffect } from "react";
import { matchPath, useLocation } from "react-router-dom";

const APP_SUFFIX = "سامانه هوشمند تصحیح آزمون";

const ROUTE_TITLES: Array<{ pattern: string; title: string }> = [
  { pattern: "/login", title: "ورود و ثبت‌نام" },
  { pattern: "/admin/login", title: "ورود پنل مدیریت امنیتی" },
  { pattern: "/admin", title: "پنل مدیریت سامانه" },
  { pattern: "/", title: "داشبورد معلم" },
  { pattern: "/classes", title: "کلاس‌ها" },
  { pattern: "/classes/:classId", title: "جزئیات کلاس" },
  { pattern: "/students", title: "دانش‌آموزان" },
  { pattern: "/students/:studentId", title: "تحلیل دانش‌آموز" },
  { pattern: "/exams", title: "آزمون‌ها" },
  { pattern: "/exams/new", title: "ایجاد آزمون جدید" },
  { pattern: "/exams/ai-builder", title: "ساخت آزمون با هوش مصنوعی" },
  { pattern: "/exams/:examId", title: "مدیریت آزمون" },
  { pattern: "/exams/:examId/students/:studentId/answer", title: "ورود و استخراج پاسخ" },
  { pattern: "/exams/:examId/students/:studentId/result", title: "جزئیات نتیجه دانش‌آموز" },
  { pattern: "/question-bank", title: "بانک سؤالات" },
  { pattern: "/review-queue", title: "صف بازبینی انسانی" },
  { pattern: "/subscription", title: "اشتراک و پلن‌ها" },
  { pattern: "/connections", title: "ارتباط معلم و دانش‌آموز" },
  { pattern: "/profile", title: "پروفایل کاربری" },
  { pattern: "/settings", title: "تنظیمات سامانه" },
  { pattern: "/student", title: "داشبورد دانش‌آموز" },
  { pattern: "/student/exams", title: "آزمون‌های من" },
  { pattern: "/student/history", title: "تاریخچه آزمون‌ها" },
  { pattern: "/student/history/:examId", title: "کارنامه آزمون" },
  { pattern: "/exam-portal/:shareToken", title: "پورتال آزمون آنلاین" },
];

export function useRouteDocumentTitle(): void {
  const { pathname } = useLocation();

  useEffect(() => {
    const matched = ROUTE_TITLES.find((entry) => matchPath(entry.pattern, pathname));
    document.title = matched ? `${matched.title} | ${APP_SUFFIX}` : APP_SUFFIX;
  }, [pathname]);
}

export function RouteTitleSync() {
  useRouteDocumentTitle();
  return null;
}
