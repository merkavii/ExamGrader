// * ==============================================================================
// *                                  App
// * ==============================================================================

import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Toaster } from "sonner";
import { LoadingState } from "@/components/common/StateViews";
import { AppLayout } from "@/components/layout/AppLayout";
import { useAuth } from "@/contexts/AuthContext";
import { AiExamBuilderPage } from "@/pages/AiExamBuilderPage";
import { AnswerEntryPage } from "@/pages/AnswerEntryPage";
import { ClassDetailPage } from "@/pages/ClassDetailPage";
import { ClassesListPage } from "@/pages/ClassesListPage";
import { ConnectionsPage } from "@/pages/ConnectionsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { ExamCreatePage } from "@/pages/ExamCreatePage";
import { ExamDetailPage } from "@/pages/ExamDetailPage";
import { ExamsListPage } from "@/pages/ExamsListPage";
import { GradeResultPage } from "@/pages/GradeResultPage";
import { LoginPage } from "@/pages/LoginPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { ProfilePage } from "@/pages/ProfilePage";
import { QuestionBankPage } from "@/pages/QuestionBankPage";
import { ReviewQueuePage } from "@/pages/ReviewQueuePage";
import { StudentDashboardPage } from "@/pages/StudentDashboardPage";
import { StudentDetailPage } from "@/pages/StudentDetailPage";
import { StudentExamsPage } from "@/pages/StudentExamsPage";
import { StudentHistoryPage } from "@/pages/StudentHistoryPage";
import { StudentResultPage } from "@/pages/StudentResultPage";
import { StudentTakeExamPage } from "@/pages/StudentTakeExamPage";
import { StudentsListPage } from "@/pages/StudentsListPage";
import { TeacherSubscriptionPage } from "@/pages/TeacherSubscriptionPage";
import type { UserRole } from "@/types/domain";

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
      <Toaster position="top-center" dir="rtl" richColors />
      <Routes>
        <Route path="/login" element={<LoginPage />} />

        <Route
          element={
            <RequireAuth>
              <AppLayout />
            </RequireAuth>
          }
        >
          {/* مسیرهای مشترک معلم و دانش‌آموز */}
          <Route path="/profile" element={<ProfilePage />} />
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

          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
