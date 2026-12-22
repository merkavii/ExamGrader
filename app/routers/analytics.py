# * ==============================================================================
# *                          Router: Analytics
# * ==============================================================================
# ? این روتر همان چیزی است که کاربر در بررسی معماری خواسته بود: نام/کد/کلاس،
# ? نمره هر آزمون، میانگین، روند، نقاط قوت/ضعف، مقایسه با کلاس، تاریخچه -
# ? همه از روی ClassAnalyticsService/StudentAnalyticsService (فقط محاسبه،
# ? بدون ذخیره‌سازی اضافه).

from fastapi import APIRouter, HTTPException

from app.dependencies import (
    ClassAnalyticsServiceDep,
    ConnectionRepositoryDep,
    ExamRepositoryDep,
    GradeResultRepositoryDep,
    SchoolClassRepositoryDep,
    StudentAnalyticsServiceDep,
    StudentRepositoryDep,
    TeacherOrLegacyDep,
)
from app.routers.exams import _ensure_exam_access
from app.schemas import DashboardSummaryResponse
from analytics.class_analytics import ExamClassAnalytics
from analytics.student_analytics import ClassComparison, StudentAnalytics
from domain.models.enums import GradingStatus

router = APIRouter(tags=["analytics"])


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    class_repository: SchoolClassRepositoryDep,
    student_repository: StudentRepositoryDep,
    exam_repository: ExamRepositoryDep,
    grade_result_repository: GradeResultRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> DashboardSummaryResponse:
    if current_teacher is None:
        classes = class_repository.list_all()
        students = student_repository.list_all()
        exams = exam_repository.list_all()
        all_results = grade_result_repository.list_all()
    else:
        classes = class_repository.list_all(teacher_id=current_teacher.id)
        exams = exam_repository.list_all(teacher_id=current_teacher.id)
        connected_ids = set(
            connection_repository.list_connected_student_ids(current_teacher.id)
        )
        students = [
            s
            for s in student_repository.list_all()
            if s.user_id is None or s.user_id in connected_ids
        ]
        exam_ids = {e.id for e in exams}
        all_results = [
            r for r in grade_result_repository.list_all() if r.exam_id in exam_ids
        ]

    graded_sheets = {(r.exam_id, r.student_id) for r in all_results}
    needs_review_count = sum(
        1 for r in all_results if r.status == GradingStatus.NEEDS_REVIEW
    )
    return DashboardSummaryResponse(
        class_count=len(classes),
        student_count=len(students),
        exam_count=len(exams),
        graded_sheet_count=len(graded_sheets),
        needs_review_count=needs_review_count,
    )


@router.get("/exams/{exam_id}/analytics", response_model=ExamClassAnalytics)
def get_exam_analytics(
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    class_analytics_service: ClassAnalyticsServiceDep,
    current_teacher: TeacherOrLegacyDep,
) -> ExamClassAnalytics:
    exam = exam_repository.get_by_id(exam_id)
    if exam:
        _ensure_exam_access(exam, current_teacher)
    return class_analytics_service.analyze_exam(exam_id)


@router.get("/students/{student_id}/analytics", response_model=StudentAnalytics)
def get_student_analytics(
    student_id: str,
    student_analytics_service: StudentAnalyticsServiceDep,
    current_teacher: TeacherOrLegacyDep,
) -> StudentAnalytics:
    _ = current_teacher
    return student_analytics_service.analyze_student(student_id)


@router.get(
    "/students/{student_id}/analytics/compare/{exam_id}",
    response_model=ClassComparison,
)
def compare_student_to_class(
    student_id: str,
    exam_id: str,
    exam_repository: ExamRepositoryDep,
    student_analytics_service: StudentAnalyticsServiceDep,
    class_analytics_service: ClassAnalyticsServiceDep,
    current_teacher: TeacherOrLegacyDep,
) -> ClassComparison:
    exam = exam_repository.get_by_id(exam_id)
    if exam:
        _ensure_exam_access(exam, current_teacher)
    class_analytics = class_analytics_service.analyze_exam(exam_id)
    if class_analytics.participant_count == 0:
        raise HTTPException(
            status_code=404, detail="No graded results found for this exam"
        )

    return student_analytics_service.compare_to_class(
        student_id, exam_id, class_analytics.average_percentage
    )
