// * ==============================================================================
// *                                  App
// * ==============================================================================

import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Toaster } from "sonner";
import { LoadingState } from "@/components/common/StateViews";
import { AppLayout } from "@/components/layout/AppLayout";
import { PageSkeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/contexts/AuthContext";
import { RouteTitleSync } from "@/hooks/useDocumentTitle";
import type { UserRole } from "@/types/domain";

// ? بارگذاری تنبل (Code Splitting) صفحات تا حجم دانلود اولیه به حداقل برسد
const AiExamBuilderPage = lazy(() =>
  import("@/pages/AiExamBuilderPage").then((m) => ({ default: m.AiExamBuilderPage }))
);
const AdminLoginPage = lazy(() =>
  import("@/pages/AdminLoginPage").then((m) => ({ default: m.AdminLoginPage }))
);
const AdminConsolePage = lazy(() =>
  import("@/pages/AdminConsolePage").then((m) => ({ default: m.AdminConsolePage }))
);
const AnswerEntryPage = lazy(() =>
  import("@/pages/AnswerEntryPage").then((m) => ({ default: m.AnswerEntryPage }))
);
const ClassDetailPage = lazy(() =>
  import("@/pages/ClassDetailPage").then((m) => ({ default: m.ClassDetailPage }))
);
const ClassesListPage = lazy(() =>
  import("@/pages/ClassesListPage").then((m) => ({ default: m.ClassesListPage }))
);
const ConnectionsPage = lazy(() =>
  import("@/pages/ConnectionsPage").then((m) => ({ default: m.ConnectionsPage }))
);
const DashboardPage = lazy(() =>
  import("@/pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);
const ExamCreatePage = lazy(() =>
  import("@/pages/ExamCreatePage").then((m) => ({ default: m.ExamCreatePage }))
);
const ExamDetailPage = lazy(() =>
  import("@/pages/ExamDetailPage").then((m) => ({ default: m.ExamDetailPage }))
);
const ExamsListPage = lazy(() =>
  import("@/pages/ExamsListPage").then((m) => ({ default: m.ExamsListPage }))
);
const GradeResultPage = lazy(() =>
  import("@/pages/GradeResultPage").then((m) => ({ default: m.GradeResultPage }))
);
const LoginPage = lazy(() =>
  import("@/pages/LoginPage").then((m) => ({ default: m.LoginPage }))
);
const NotFoundPage = lazy(() =>
  import("@/pages/NotFoundPage").then((m) => ({ default: m.NotFoundPage }))
);
const ProfilePage = lazy(() =>
  import("@/pages/ProfilePage").then((m) => ({ default: m.ProfilePage }))
);
const QuestionBankPage = lazy(() =>
  import("@/pages/QuestionBankPage").then((m) => ({ default: m.QuestionBankPage }))
);
const ReviewQueuePage = lazy(() =>
  import("@/pages/ReviewQueuePage").then((m) => ({ default: m.ReviewQueuePage }))
);
const SettingsPage = lazy(() =>
  import("@/pages/SettingsPage").then((m) => ({ default: m.SettingsPage }))
);
const StudentDashboardPage = lazy(() =>
  import("@/pages/StudentDashboardPage").then((m) => ({ default: m.StudentDashboardPage }))
);
const StudentDetailPage = lazy(() =>
  import("@/pages/StudentDetailPage").then((m) => ({ default: m.StudentDetailPage }))
);
const StudentExamsPage = lazy(() =>
  import("@/pages/StudentExamsPage").then((m) => ({ default: m.StudentExamsPage }))
);
const StudentHistoryPage = lazy(() =>
  import("@/pages/StudentHistoryPage").then((m) => ({ default: m.StudentHistoryPage }))
);
const StudentResultPage = lazy(() =>
  import("@/pages/StudentResultPage").then((m) => ({ default: m.StudentResultPage }))
);
const StudentTakeExamPage = lazy(() =>
  import("@/pages/StudentTakeExamPage").then((m) => ({ default: m.StudentTakeExamPage }))
);
const StudentsListPage = lazy(() =>
  import("@/pages/StudentsListPage").then((m) => ({ default: m.StudentsListPage }))
);
const TeacherSubscriptionPage = lazy(() =>
  import("@/pages/TeacherSubscriptionPage").then((m) => ({
    default: m.TeacherSubscriptionPage,
  }))
);

function PageFallback() {
  return <PageSkeleton label="در حال بارگذاری صفحه..." />;
}

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <LoadingState label="در حال بررسی نشست کاربری..." />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  return <>{children}</>;
}

function RequireRole({
  role,
  children,
}: {
  role: UserRole;
  children: React.ReactNode;
}) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== role) {
    return <Navigate to={user.role === "teacher" ? "/" : "/student"} replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <BrowserRouter>
      <RouteTitleSync />
      <Toaster position="top-center" dir="rtl" richColors />
      <Suspense fallback={<PageFallback />}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/admin/login" element={<AdminLoginPage />} />
          <Route path="/admin" element={<AdminConsolePage />} />

          <Route
            element={
              <RequireAuth>
                <AppLayout />
              </RequireAuth>
            }
          >
            {/* مسیرهای مشترک معلم و دانش‌آموز */}
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/connections" element={<ConnectionsPage />} />

            {/* مسیرهای مخصوص معلم */}
            <Route
              path="/"
              element={
                <RequireRole role="teacher">
                  <DashboardPage />
                </RequireRole>
              }
            />
            <Route
              path="/classes"
              element={
                <RequireRole role="teacher">
                  <ClassesListPage />
                </RequireRole>
              }
            />
            <Route
              path="/classes/:classId"
              element={
                <RequireRole role="teacher">
                  <ClassDetailPage />
                </RequireRole>
              }
            />
            <Route
              path="/students"
              element={
                <RequireRole role="teacher">
                  <StudentsListPage />
                </RequireRole>
              }
            />
            <Route
              path="/students/:studentId"
              element={
                <RequireRole role="teacher">
                  <StudentDetailPage />
                </RequireRole>
              }
            />
            <Route
              path="/exams"
              element={
                <RequireRole role="teacher">
                  <ExamsListPage />
                </RequireRole>
              }
            />
            <Route
              path="/exams/new"
              element={
                <RequireRole role="teacher">
                  <ExamCreatePage />
                </RequireRole>
              }
            />
            <Route
              path="/exams/ai-builder"
              element={
                <RequireRole role="teacher">
                  <AiExamBuilderPage />
                </RequireRole>
              }
            />
            <Route
              path="/exams/:examId"
              element={
                <RequireRole role="teacher">
                  <ExamDetailPage />
                </RequireRole>
              }
            />
            <Route
              path="/exams/:examId/students/:studentId/answer"
              element={
                <RequireRole role="teacher">
                  <AnswerEntryPage />
                </RequireRole>
              }
            />
            <Route
              path="/exams/:examId/students/:studentId/result"
              element={
                <RequireRole role="teacher">
                  <GradeResultPage />
                </RequireRole>
              }
            />
            <Route
              path="/question-bank"
              element={
                <RequireRole role="teacher">
                  <QuestionBankPage />
                </RequireRole>
              }
            />
            <Route
              path="/review-queue"
              element={
                <RequireRole role="teacher">
                  <ReviewQueuePage />
                </RequireRole>
              }
            />
            <Route
              path="/subscription"
              element={
                <RequireRole role="teacher">
                  <TeacherSubscriptionPage />
                </RequireRole>
              }
            />

            {/* مسیرهای مخصوص دانش‌آموز */}
            <Route
              path="/student"
              element={
                <RequireRole role="student">
                  <StudentDashboardPage />
                </RequireRole>
              }
            />
            <Route
              path="/student/exams"
              element={
                <RequireRole role="student">
                  <StudentExamsPage />
                </RequireRole>
              }
            />
            <Route
              path="/student/history"
              element={
                <RequireRole role="student">
                  <StudentHistoryPage />
                </RequireRole>
              }
            />
            <Route
              path="/student/history/:examId"
              element={
                <RequireRole role="student">
                  <StudentResultPage />
                </RequireRole>
              }
            />
            <Route
              path="/exam-portal/:shareToken"
              element={
                <RequireRole role="student">
                  <StudentTakeExamPage />
                </RequireRole>
              }
            />
          </Route>

          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
