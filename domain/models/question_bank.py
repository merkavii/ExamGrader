# * ==============================================================================
# *                          Question Bank Domain Model
# * ==============================================================================

from datetime import datetime, timezone
import uuid

from pydantic import BaseModel, Field

from domain.models.enums import QuestionType
from domain.models.exam import CorrectAnswer, QuestionImage
from domain.models.rubric import Rubric


class QuestionBankItem(BaseModel):
    """سؤال ذخیره‌شده در بانک سؤال معلم برای استفاده مجدد بین آزمون‌ها."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    owner_teacher_id: str | None = None
    question_text: str = Field(min_length=1)
    question_type: QuestionType
    correct_answer: CorrectAnswer
    max_score: float = Field(gt=0)
    numeric_tolerance: float | None = Field(default=None, ge=0)
    rubric: Rubric | None = None
    options: list[str] | None = None
    image: QuestionImage | None = None
    topic: str | None = None
    usage_count: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
