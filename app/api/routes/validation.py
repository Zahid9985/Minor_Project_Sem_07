from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.entities import Question
from app.models.enums import QuestionStatus
from app.schemas.schemas import AIValidationOutput, ValidationRequest
from app.services.duplicate_service import DuplicateService

router = APIRouter(prefix="/validation", tags=["validation"])


@router.post("/duplicates")
async def check_duplicate(
    payload: ValidationRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    question = await db.get(Question, payload.question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    return await DuplicateService(db).check_duplicate(
        question.course_id,
        question.question_text,
        payload.embedding,
    )


@router.post("/ai/{question_id}", response_model=AIValidationOutput)
async def apply_ai_validation(
    question_id: int,
    payload: AIValidationOutput,
    db: AsyncSession = Depends(get_db),
) -> AIValidationOutput:
    """Record provider-validated structured output on a question."""
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    question.validation_report = payload.model_dump()
    question.status = (
        QuestionStatus.Approved
        if payload.valid and payload.syllabus_relevant and payload.co_aligned
        else QuestionStatus.Invalid
    )
    await db.commit()
    await db.refresh(question)
    return payload
