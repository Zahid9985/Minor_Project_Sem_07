from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.entities import Question, QuestionVersion
from app.models.enums import QuestionStatus
from app.schemas.schemas import QuestionCreate, QuestionResponse, QuestionUpdate

router = APIRouter(prefix="/questions", tags=["questions"])


@router.post("", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
async def create_question(
    payload: QuestionCreate,
    x_user_id: int = Header(..., alias="X-User-ID"),
    db: AsyncSession = Depends(get_db),
) -> Question:
    values = payload.model_dump(exclude={"embedding"})
    question = Question(
        **values,
        embedding=payload.embedding,
        created_by=x_user_id,
        status=QuestionStatus.Draft,
        version=1,
    )
    db.add(question)
    await db.flush()
    db.add(
        QuestionVersion(
            question_id=question.id,
            version_number=1,
            question_text=question.question_text,
            change_reason="Original",
            changed_by=x_user_id,
        )
    )
    await db.commit()
    await db.refresh(question)
    return question


@router.get("", response_model=list[QuestionResponse])
async def list_questions(
    course_id: int | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[Question]:
    statement = select(Question).order_by(Question.id)
    if course_id is not None:
        statement = statement.where(Question.course_id == course_id)
    result = await db.execute(statement)
    return list(result.scalars())


@router.get("/{question_id}", response_model=QuestionResponse)
async def get_question(question_id: int, db: AsyncSession = Depends(get_db)) -> Question:
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    return question


@router.patch("/{question_id}", response_model=QuestionResponse)
async def update_question(
    question_id: int,
    payload: QuestionUpdate,
    x_user_id: int = Header(..., alias="X-User-ID"),
    db: AsyncSession = Depends(get_db),
) -> Question:
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")

    values = payload.model_dump(exclude={"change_reason", "embedding"}, exclude_unset=True)
    if payload.embedding is not None:
        values["embedding"] = payload.embedding
    for field, value in values.items():
        setattr(question, field, value)
    question.version += 1
    db.add(
        QuestionVersion(
            question_id=question.id,
            version_number=question.version,
            question_text=question.question_text,
            change_reason=payload.change_reason,
            changed_by=x_user_id,
        )
    )
    await db.commit()
    await db.refresh(question)
    return question
