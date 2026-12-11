from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.entities import AuditLog, Question, QuestionVersion, User
from app.models.enums import QuestionStatus
from app.schemas.schemas import (
    AIValidationOutput,
    AcceptCorrectionRequest,
    QuestionResponse,
    RegenerateRequest,
    RegenerateResponse,
    RegeneratedCandidate,
    ValidationRequest,
)
from app.services.duplicate_service import DuplicateService, normalize_question_text
from app.services.embedding_service import compute_local_embedding, cosine_similarity
from app.services.question_validation_service import QuestionValidationService, load_ai_settings

router = APIRouter(prefix="/validation", tags=["validation"])


@router.post("/question/{question_id}", response_model=AIValidationOutput)
async def run_question_validation(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AIValidationOutput:
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    return await QuestionValidationService(db).validate_question(
        question, performed_by=current_user.id, auto_update_status=True
    )


@router.post("/regenerate/{question_id}", response_model=RegenerateResponse)
async def regenerate_question_alternatives(
    question_id: int,
    payload: RegenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RegenerateResponse:
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")

    candidates = await QuestionValidationService(db).generate_alternatives(
        question,
        count=payload.count,
        target_bloom=payload.target_bloom.value if payload.target_bloom else None,
        instruction=payload.instruction,
    )
    db.add(
        AuditLog(
            entity_type="Question",
            entity_id=question.id,
            action="AI_Alternatives_Generated",
            performed_by=current_user.id,
            metadata_json={"count": len(candidates)},
        )
    )
    await db.commit()
    return RegenerateResponse(
        question_id=question.id,
        candidates=[RegeneratedCandidate(**c) for c in candidates],
    )


@router.post("/accept-correction/{question_id}", response_model=QuestionResponse)
async def accept_ai_correction(
    question_id: int,
    payload: AcceptCorrectionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Question:
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")

    question.question_text = payload.question_text
    if payload.bloom_level is not None:
        question.bloom_level = payload.bloom_level
    question.embedding = compute_local_embedding(payload.question_text)
    question.source = "AI_Corrected"
    question.status = QuestionStatus.AI_Corrected
    question.version += 1

    db.add(
        QuestionVersion(
            question_id=question.id,
            version_number=question.version,
            question_text=question.question_text,
            bloom_level=question.bloom_level.value,
            marks=question.marks,
            change_reason=payload.change_reason,
            ai_model="local-neural-nlp",
            changed_by=current_user.id,
        )
    )
    await db.flush()

    # Every AI-suggested / regenerated question must pass validation before approval
    await QuestionValidationService(db).validate_question(
        question, performed_by=current_user.id, auto_update_status=True
    )
    if question.validation_report and question.validation_report.get("valid"):
        question.status = QuestionStatus.AI_Corrected
        await db.commit()
        await db.refresh(question)
    return question


@router.post("/duplicates")
async def check_duplicate(
    payload: ValidationRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    question = await db.get(Question, payload.question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    ai_cfg = await load_ai_settings(db)
    threshold = float(ai_cfg.get("duplicate_similarity_threshold", 0.85))
    return await DuplicateService(db, threshold=threshold).check_duplicate(
        question.course_id,
        question.question_text,
        payload.embedding,
        exclude_question_id=question.id,
    )


@router.get("/duplicates/scan/{course_id}")
async def scan_course_duplicates(
    course_id: int,
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    """Scan an entire course's question bank for exact and semantic duplicate pairs."""
    ai_cfg = await load_ai_settings(db)
    threshold = float(ai_cfg.get("duplicate_similarity_threshold", 0.85))
    questions = list(
        (
            await db.execute(
                select(Question)
                .where(
                    Question.course_id == course_id,
                    Question.status != QuestionStatus.Rejected,
                    Question.status != QuestionStatus.Archived,
                )
                .order_by(Question.id)
            )
        ).scalars()
    )

    pairs: list[dict[str, object]] = []
    for i in range(len(questions)):
        q1 = questions[i]
        e1 = q1.embedding or compute_local_embedding(q1.question_text)
        n1 = normalize_question_text(q1.question_text)
        for j in range(i + 1, len(questions)):
            q2 = questions[j]
            n2 = normalize_question_text(q2.question_text)
            if n1 == n2:
                pairs.append({
                    "kind": "exact",
                    "score": 1.0,
                    "question_a": {"id": q1.id, "text": q1.question_text, "status": q1.status.value},
                    "question_b": {"id": q2.id, "text": q2.question_text, "status": q2.status.value},
                })
                continue
            e2 = q2.embedding or compute_local_embedding(q2.question_text)
            sim = cosine_similarity(e1, e2)
            if sim >= threshold:
                pairs.append({
                    "kind": "semantic",
                    "score": round(sim, 4),
                    "question_a": {"id": q1.id, "text": q1.question_text, "status": q1.status.value},
                    "question_b": {"id": q2.id, "text": q2.question_text, "status": q2.status.value},
                })

    return {"course_id": course_id, "threshold": threshold, "matches": pairs}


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
