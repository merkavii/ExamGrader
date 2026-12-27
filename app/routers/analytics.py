# * ==============================================================================
# *                          Router: Analytics
# * ==============================================================================
# ? این روتر همان چیزی است که کاربر در بررسی معماری خواسته بود: نام/کد/کلاس،
# ? نمره هر آزمون، میانگین، روند، نقاط قوت/ضعف، مقایسه با کلاس، تاریخچه -
# ? همه از روی ClassAnalyticsService/StudentAnalyticsService (فقط محاسبه،
# ? بدون ذخیره‌سازی اضافه).

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, or_, select

from app.dependencies import (
    ClassAnalyticsServiceDep,
    ConnectionRepositoryDep,
    DbSession,
    ExamRepositoryDep,
    GradeResultRepositoryDep,
    SchoolClassRepositoryDep,
    StudentAnalyticsServiceDep,
    StudentRepositoryDep,
    TeacherOrLegacyDep,
)
from app.routers.exams import _ensure_exam_access
from app.routers.students import _ensure_student_visible
from app.schemas import DashboardSummaryResponse
from analytics.class_analytics import ExamClassAnalytics
from analytics.student_analytics import ClassComparison, StudentAnalytics
from domain.models.enums import GradingStatus
from infrastructure.database.models import (
    ExamORM,
    GradeResultORM,
    SchoolClassORM,
    StudentORM,
)

router = APIRouter(tags=["analytics"])


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    session: DbSession,
    connection_repository: ConnectionRepositoryDep,
    current_teacher: TeacherOrLegacyDep,
) -> DashboardSummaryResponse:
    # ? استفاده مستقیم از SQL COUNT به‌جای بارگذاری کل جداول در حافظه
    if current_teacher is None:
        class_count = int(session.scalar(select(func.count(SchoolClassORM.id))) or 0)
        student_count = int(session.scalar(select(func.count(StudentORM.id))) or 0)
        exam_ids_stmt = select(ExamORM.id).where(ExamORM.is_deleted.is_(False))
        exam_count = int(
            session.scalar(select(func.count(ExamORM.id)).where(ExamORM.is_deleted.is_(False))) or 0
        )
        graded_sheet_count = int(
            session.scalar(
                select(func.count(func.distinct(GradeResultORM.exam_id + ":" + GradeResultORM.student_id)))
                .where(GradeResultORM.exam_id.in_(exam_ids_stmt))
            )
            or 0
        )
        needs_review_count = int(
            session.scalar(
                select(func.count(GradeResultORM.id)).where(
                    GradeResultORM.exam_id.in_(exam_ids_stmt),
                    GradeResultORM.status == GradingStatus.NEEDS_REVIEW.value,
                )
            )
            or 0
        )
    else:
        class_count = int(
            session.scalar(
                select(func.count(SchoolClassORM.id)).where(
                    or_(
                        SchoolClassORM.owner_teacher_id == current_teacher.id,
                        SchoolClassORM.owner_teacher_id.is_(None),
                    )
                )
            )
            or 0
        )
        connected_ids = connection_repository.list_connected_student_ids(current_teacher.id)
        if connected_ids:
            student_filter = or_(StudentORM.user_id.is_(None), StudentORM.user_id.in_(connected_ids))
        else:
            student_filter = StudentORM.user_id.is_(None)
        student_count = int(
            session.scalar(select(func.count(StudentORM.id)).where(student_filter)) or 0
        )
        teacher_exam_filter = (
            ExamORM.is_deleted.is_(False),
            or_(
                ExamORM.owner_teacher_id == current_teacher.id,
                ExamORM.owner_teacher_id.is_(None),
            ),
        )
        exam_ids_stmt = select(ExamORM.id).where(*teacher_exam_filter)
        exam_count = int(
            session.scalar(select(func.count(ExamORM.id)).where(*teacher_exam_filter)) or 0
        )
        graded_sheet_count = int(
            session.scalar(
                select(func.count(func.distinct(GradeResultORM.exam_id + ":" + GradeResultORM.student_id)))
                .where(GradeResultORM.exam_id.in_(exam_ids_stmt))
            )
            or 0
        )
        needs_review_count = int(
            session.scalar(
                select(func.count(GradeResultORM.id)).where(
                    GradeResultORM.exam_id.in_(exam_ids_stmt),
                    GradeResultORM.status == GradingStatus.NEEDS_REVIEW.value,
                )
            )
            or 0
        )

    return DashboardSummaryResponse(
        class_count=class_count,
        student_count=student_count,
        exam_count=exam_count,
        graded_sheet_count=graded_sheet_count,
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
    student_repository: StudentRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
    student_analytics_service: StudentAnalyticsServiceDep,
    current_teacher: TeacherOrLegacyDep,
) -> StudentAnalytics:
    student = student_repository.get_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    _ensure_student_visible(student, current_teacher, connection_repository)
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
