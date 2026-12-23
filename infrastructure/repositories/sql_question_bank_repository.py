# * ==============================================================================
# *                   SqlQuestionBankRepository (Implementation)
# * ==============================================================================

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from domain.models.question_bank import QuestionBankItem
from infrastructure.database.mappers import (
    question_bank_from_orm,
    question_bank_to_orm,
)
from infrastructure.database.models import QuestionBankItemORM


class SqlQuestionBankRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, item: QuestionBankItem) -> QuestionBankItem:
        orm_item = question_bank_to_orm(item)
        self._session.add(orm_item)
        self._session.commit()
        return question_bank_from_orm(orm_item)

    def get_by_id(self, item_id: str) -> QuestionBankItem | None:
        orm_item = self._session.get(QuestionBankItemORM, item_id)
        return question_bank_from_orm(orm_item) if orm_item else None

    def list_all(
        self,
        teacher_id: str | None = None,
        query: str | None = None,
        question_type: str | None = None,
        topic: str | None = None,
    ) -> list[QuestionBankItem]:
        stmt = select(QuestionBankItemORM)
        if teacher_id is not None:
            stmt = stmt.where(
                or_(
                    QuestionBankItemORM.owner_teacher_id == teacher_id,
                    QuestionBankItemORM.owner_teacher_id.is_(None),
                )
            )
        if question_type and question_type.strip():
            stmt = stmt.where(QuestionBankItemORM.question_type == question_type.strip())
        if topic and topic.strip():
            stmt = stmt.where(QuestionBankItemORM.topic.ilike(f"%{topic.strip()}%"))
        if query and query.strip():
            pattern = f"%{query.strip()}%"
            stmt = stmt.where(
                or_(
                    QuestionBankItemORM.question_text.ilike(pattern),
                    QuestionBankItemORM.topic.ilike(pattern),
                )
            )
        stmt = stmt.order_by(QuestionBankItemORM.created_at.desc())
        rows = self._session.scalars(stmt).all()
        return [question_bank_from_orm(r) for r in rows]

    def increment_usage(self, item_id: str) -> QuestionBankItem | None:
        orm_item = self._session.get(QuestionBankItemORM, item_id)
        if not orm_item:
            return None
        orm_item.usage_count = int(orm_item.usage_count or 0) + 1
        self._session.commit()
        return question_bank_from_orm(orm_item)

    def delete(self, item_id: str) -> bool:
        orm_item = self._session.get(QuestionBankItemORM, item_id)
        if not orm_item:
            return False
        self._session.delete(orm_item)
        self._session.commit()
        return True
