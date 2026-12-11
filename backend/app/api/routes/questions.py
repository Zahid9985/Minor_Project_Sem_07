from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.entities import AuditLog, Question, QuestionVersion, User
from app.models.enums import BloomLevel, Difficulty, QuestionStatus, QuestionType
from app.schemas.schemas import (
    QuestionCreate,
    QuestionResponse,
    QuestionUpdate,
    QuestionVersionResponse,
)
from app.services.embedding_service import compute_local_embedding

router = APIRouter(prefix="/questions", tags=["questions"])


@router.post("", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
async def create_question(
    payload: QuestionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Question:
    values = payload.model_dump(exclude={"embedding"})
    embedding = payload.embedding or compute_local_embedding(payload.question_text)
    question = Question(
        **values,
        embedding=embedding,
        created_by=current_user.id,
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
            bloom_level=question.bloom_level.value,
            marks=question.marks,
            change_reason="Original",
            changed_by=current_user.id,
        )
    )
    db.add(
        AuditLog(
            entity_type="Question",
            entity_id=question.id,
            action="Question_Created",
            performed_by=current_user.id,
            metadata_json={"course_id": question.course_id, "marks": question.marks},
        )
    )
    await db.commit()
    await db.refresh(question)
    return question


@router.get("", response_model=list[QuestionResponse])
async def list_questions(
    course_id: int | None = None,
    unit_id: int | None = None,
    co_id: int | None = None,
    status_filter: QuestionStatus | None = None,
    bloom_level: BloomLevel | None = None,
    difficulty: Difficulty | None = None,
    question_type: QuestionType | None = None,
    q: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[Question]:
    statement = select(Question).order_by(Question.id.desc())
    if course_id is not None:
        statement = statement.where(Question.course_id == course_id)
    if unit_id is not None:
        statement = statement.where(Question.unit_id == unit_id)
    if co_id is not None:
        statement = statement.where(Question.co_id == co_id)
    if status_filter is not None:
        statement = statement.where(Question.status == status_filter)
    if bloom_level is not None:
        statement = statement.where(Question.bloom_level == bloom_level)
    if difficulty is not None:
        statement = statement.where(Question.difficulty == difficulty)
    if question_type is not None:
        statement = statement.where(Question.question_type == question_type)
    if q:
        statement = statement.where(Question.question_text.ilike(f"%{q}%"))
    result = await db.execute(statement)
    return list(result.scalars())


@router.get("/{question_id}", response_model=QuestionResponse)
async def get_question(question_id: int, db: AsyncSession = Depends(get_db)) -> Question:
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    return question


@router.get("/{question_id}/versions", response_model=list[QuestionVersionResponse])
async def get_question_versions(
    question_id: int, db: AsyncSession = Depends(get_db)
) -> list[QuestionVersion]:
    result = await db.execute(
        select(QuestionVersion)
        .where(QuestionVersion.question_id == question_id)
        .order_by(QuestionVersion.version_number.desc())
    )
    return list(result.scalars())


@router.patch("/{question_id}", response_model=QuestionResponse)
async def update_question(
    question_id: int,
    payload: QuestionUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Question:
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")

    values = payload.model_dump(exclude={"change_reason", "embedding"}, exclude_unset=True)
    if payload.embedding is not None:
        values["embedding"] = payload.embedding
    elif "question_text" in values:
        values["embedding"] = compute_local_embedding(values["question_text"])

    for field, value in values.items():
        setattr(question, field, value)
    question.version += 1
    db.add(
        QuestionVersion(
            question_id=question.id,
            version_number=question.version,
            question_text=question.question_text,
            bloom_level=question.bloom_level.value,
            marks=question.marks,
            change_reason=payload.change_reason,
            changed_by=current_user.id,
        )
    )
    db.add(
        AuditLog(
            entity_type="Question",
            entity_id=question.id,
            action="Question_Updated",
            performed_by=current_user.id,
            metadata_json={"version": question.version, "reason": payload.change_reason},
        )
    )
    await db.commit()
    await db.refresh(question)
    return question


@router.post("/{question_id}/approve", response_model=QuestionResponse)
async def approve_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Question:
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    question.status = QuestionStatus.Approved
    question.approved_by = current_user.id
    question.version += 1
    db.add(
        QuestionVersion(
            question_id=question.id,
            version_number=question.version,
            question_text=question.question_text,
            bloom_level=question.bloom_level.value,
            marks=question.marks,
            change_reason="Faculty_Approved",
            changed_by=current_user.id,
        )
    )
    db.add(
        AuditLog(
            entity_type="Question",
            entity_id=question.id,
            action="Question_Approved",
            performed_by=current_user.id,
            metadata_json={"version": question.version},
        )
    )
    await db.commit()
    await db.refresh(question)
    return question


@router.post("/{question_id}/reject", response_model=QuestionResponse)
async def reject_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Question:
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    question.status = QuestionStatus.Rejected
    db.add(
        AuditLog(
            entity_type="Question",
            entity_id=question.id,
            action="Question_Rejected",
            performed_by=current_user.id,
        )
    )
    await db.commit()
    await db.refresh(question)
    return question


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    await db.delete(question)
    await db.commit()
