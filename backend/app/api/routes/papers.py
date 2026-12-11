from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.entities import (
    AuditLog,
    Course,
    CourseOutcome,
    PaperBlueprint,
    PaperQuestion,
    Question,
    QuestionPaper,
    QuestionVersion,
    Unit,
    User,
)
from app.models.enums import PaperStatus, QuestionStatus, UserRole
from app.schemas.schemas import (
    PaperCreate,
    PaperDetailResponse,
    PaperQuestionDetail,
    PaperQuestionInlineEdit,
    PaperQuestionReorder,
    PaperQuestionReplace,
    PaperResponse,
)
from app.services.ai_service import get_ai_provider
from app.services.document_generator import DocumentGeneratorService
from app.services.embedding_service import compute_local_embedding
from app.services.paper_engine import BlueprintConstraintError, PaperEngine
from app.services.question_validation_service import load_ai_settings

router = APIRouter(prefix="/papers", tags=["papers"])


async def _load_paper_detail(db: AsyncSession, paper_id: int) -> PaperDetailResponse:
    paper = (
        await db.execute(
            select(QuestionPaper)
            .where(QuestionPaper.id == paper_id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")
    rows = list(
        (
            await db.execute(
                select(PaperQuestion)
                .where(PaperQuestion.paper_id == paper_id)
                .order_by(PaperQuestion.question_order)
                .options(selectinload(PaperQuestion.question))
            )
        ).scalars()
    )
    items = [PaperQuestionDetail.model_validate(r) for r in rows]
    base = PaperResponse.model_validate(paper)
    return PaperDetailResponse(**base.model_dump(), items=items)


@router.post("/generate", response_model=PaperDetailResponse, status_code=status.HTTP_201_CREATED)
async def generate_paper(
    payload: PaperCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperDetailResponse:
    course = await db.get(Course, payload.course_id)
    blueprint = await db.get(PaperBlueprint, payload.blueprint_id)
    if course is None or blueprint is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course or Blueprint not found")
    if blueprint.course_id != payload.course_id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Blueprint belongs to a different course",
        )

    engine = PaperEngine(db)
    try:
        selected = await engine.generate(
            payload.course_id,
            blueprint,
            allow_ai_gap_fill=payload.allow_ai_gap_fill,
            performed_by=current_user.id,
        )
    except BlueprintConstraintError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    title = payload.title or f"{course.course_code} — {blueprint.exam_type} ({payload.academic_year})"
    paper = QuestionPaper(
        title=title,
        course_id=payload.course_id,
        blueprint_id=payload.blueprint_id,
        template_id=payload.template_id,
        academic_year=payload.academic_year,
        status=PaperStatus.Draft,
        version=1,
        created_by=current_user.id,
    )
    db.add(paper)
    await db.flush()
    for section_name, question_order, question in selected:
        db.add(
            PaperQuestion(
                paper_id=paper.id,
                question_id=question.id,
                section_name=section_name,
                question_order=question_order,
                marks=question.marks,
                custom_label=f"Q{question_order}",
            )
        )
    await db.flush()

    summary = await engine.validate_paper(paper)
    paper.validation_summary = summary
    if summary.get("ready"):
        paper.status = PaperStatus.Validated

    db.add(
        AuditLog(
            entity_type="QuestionPaper",
            entity_id=paper.id,
            action="Paper_Generated",
            performed_by=current_user.id,
            metadata_json={
                "blueprint_id": blueprint.id,
                "question_count": len(selected),
                "ready": summary.get("ready"),
            },
        )
    )
    await db.commit()
    return await _load_paper_detail(db, paper.id)


@router.get("", response_model=list[PaperResponse])
async def list_papers(
    course_id: int | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[QuestionPaper]:
    stmt = select(QuestionPaper).order_by(QuestionPaper.id.desc())
    if course_id is not None:
        stmt = stmt.where(QuestionPaper.course_id == course_id)
    result = await db.execute(stmt)
    return list(result.scalars())


@router.get("/{paper_id}", response_model=PaperDetailResponse)
async def get_paper(paper_id: int, db: AsyncSession = Depends(get_db)) -> PaperDetailResponse:
    return await _load_paper_detail(db, paper_id)


@router.post("/{paper_id}/validate", response_model=PaperDetailResponse)
async def validate_paper(
    paper_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperDetailResponse:
    paper = await db.get(QuestionPaper, paper_id)
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")

    summary = await PaperEngine(db).validate_paper(paper)
    paper.validation_summary = summary
    if paper.status != PaperStatus.Finalized:
        paper.status = PaperStatus.Validated if summary.get("ready") else PaperStatus.Draft

    db.add(
        AuditLog(
            entity_type="QuestionPaper",
            entity_id=paper.id,
            action="Paper_Revalidated",
            performed_by=current_user.id,
            metadata_json={"ready": summary.get("ready"), "issues": summary.get("issues", [])},
        )
    )
    await db.commit()
    return await _load_paper_detail(db, paper_id)


@router.patch("/{paper_id}/questions/{pq_id}", response_model=PaperDetailResponse)
async def inline_edit_paper_question(
    paper_id: int,
    pq_id: int,
    payload: PaperQuestionInlineEdit,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperDetailResponse:
    paper = await db.get(QuestionPaper, paper_id)
    pq = await db.get(PaperQuestion, pq_id)
    if paper is None or pq is None or pq.paper_id != paper_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper question not found")

    q = await db.get(Question, pq.question_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")

    if payload.question_text is not None:
        q.question_text = payload.question_text
        q.embedding = compute_local_embedding(payload.question_text)
    if payload.marks is not None:
        q.marks = payload.marks
        pq.marks = payload.marks
    if payload.bloom_level is not None:
        q.bloom_level = payload.bloom_level

    q.version += 1
    db.add(
        QuestionVersion(
            question_id=q.id,
            version_number=q.version,
            question_text=q.question_text,
            bloom_level=q.bloom_level.value,
            marks=q.marks,
            change_reason="Edited_In_Paper_Preview",
            changed_by=current_user.id,
        )
    )
    paper.version += 1
    await db.flush()

    summary = await PaperEngine(db).validate_paper(paper)
    paper.validation_summary = summary
    paper.status = PaperStatus.Validated if summary.get("ready") else PaperStatus.Draft
    await db.commit()
    return await _load_paper_detail(db, paper_id)


@router.post("/{paper_id}/questions/{pq_id}/replace", response_model=PaperDetailResponse)
async def replace_paper_question(
    paper_id: int,
    pq_id: int,
    payload: PaperQuestionReplace,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperDetailResponse:
    paper = await db.get(QuestionPaper, paper_id)
    pq = await db.get(PaperQuestion, pq_id)
    new_q = await db.get(Question, payload.new_question_id)
    if paper is None or pq is None or pq.paper_id != paper_id or new_q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper or Question not found")

    pq.question_id = new_q.id
    pq.marks = new_q.marks
    paper.version += 1
    db.add(
        AuditLog(
            entity_type="QuestionPaper",
            entity_id=paper.id,
            action="Paper_Question_Replaced",
            performed_by=current_user.id,
            metadata_json={"paper_question_id": pq.id, "new_question_id": new_q.id},
        )
    )
    await db.flush()

    summary = await PaperEngine(db).validate_paper(paper)
    paper.validation_summary = summary
    paper.status = PaperStatus.Validated if summary.get("ready") else PaperStatus.Draft
    await db.commit()
    return await _load_paper_detail(db, paper_id)


@router.post("/{paper_id}/questions/{pq_id}/regenerate", response_model=PaperDetailResponse)
async def regenerate_paper_question_slot(
    paper_id: int,
    pq_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperDetailResponse:
    paper = await db.get(QuestionPaper, paper_id)
    pq = await db.get(PaperQuestion, pq_id)
    if paper is None or pq is None or pq.paper_id != paper_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper question not found")

    old_q = await db.get(Question, pq.question_id)
    if old_q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")

    course = await db.get(Course, old_q.course_id)
    unit = await db.get(Unit, old_q.unit_id)
    co = await db.get(CourseOutcome, old_q.co_id)
    ai_cfg = await load_ai_settings(db)
    provider = get_ai_provider(ai_cfg)

    alts = await provider.generate_alternatives(
        old_q.question_text,
        2,
        {
            "course_name": course.course_name if course else "",
            "unit_title": unit.unit_title if unit else "",
            "topics": unit.topics if unit else [],
            "topic": old_q.topic,
            "co_code": co.co_code if co else "",
            "bloom_level": old_q.bloom_level.value,
            "marks": old_q.marks,
            "difficulty": old_q.difficulty.value,
        },
    )
    chosen_text = next((a for a in alts if a.strip() != old_q.question_text.strip()), alts[0])
    val = await provider.validate_question(
        chosen_text,
        {
            "course_name": course.course_name if course else "",
            "unit_title": unit.unit_title if unit else "",
            "topics": unit.topics if unit else [],
            "topic": old_q.topic,
            "co_code": co.co_code if co else "",
            "declared_bloom": old_q.bloom_level.value,
            "marks": old_q.marks,
            "difficulty": old_q.difficulty.value,
        },
        co.description if co else "",
    )

    new_q = Question(
        course_id=old_q.course_id,
        unit_id=old_q.unit_id,
        co_id=old_q.co_id,
        topic=old_q.topic,
        question_text=chosen_text,
        marks=old_q.marks,
        question_type=old_q.question_type,
        bloom_level=old_q.bloom_level,
        difficulty=old_q.difficulty,
        keywords=old_q.keywords,
        source="AI_Generated",
        question_group_id=old_q.question_group_id,
        status=QuestionStatus.Approved if val.valid else QuestionStatus.AI_Corrected,
        validation_report=val.model_dump(),
        embedding=compute_local_embedding(chosen_text),
        version=1,
        created_by=current_user.id,
        approved_by=current_user.id if val.valid else None,
    )
    db.add(new_q)
    await db.flush()
    db.add(
        QuestionVersion(
            question_id=new_q.id,
            version_number=1,
            question_text=chosen_text,
            bloom_level=new_q.bloom_level.value,
            marks=new_q.marks,
            change_reason="AI_Regenerated_In_Paper",
            ai_model=val.ai_provider,
            changed_by=current_user.id,
        )
    )
    pq.question_id = new_q.id
    paper.version += 1
    await db.flush()

    summary = await PaperEngine(db).validate_paper(paper)
    paper.validation_summary = summary
    paper.status = PaperStatus.Validated if summary.get("ready") else PaperStatus.Draft
    await db.commit()
    return await _load_paper_detail(db, paper_id)


@router.post("/{paper_id}/reorder", response_model=PaperDetailResponse)
async def reorder_paper_questions(
    paper_id: int,
    payload: PaperQuestionReorder,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperDetailResponse:
    paper = await db.get(QuestionPaper, paper_id)
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")

    rows = list(
        (await db.execute(select(PaperQuestion).where(PaperQuestion.paper_id == paper_id))).scalars()
    )
    row_map = {r.id: r for r in rows}
    if set(payload.ordered_paper_question_ids) != set(row_map.keys()):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Ordered IDs must match all questions on the paper.",
        )

    # Shift to negative temp order first to avoid unique constraint collision
    for idx, pq_id in enumerate(payload.ordered_paper_question_ids, start=1):
        row_map[pq_id].question_order = -idx
    await db.flush()
    for idx, pq_id in enumerate(payload.ordered_paper_question_ids, start=1):
        row_map[pq_id].question_order = idx
        row_map[pq_id].custom_label = f"Q{idx}"

    paper.version += 1
    await db.commit()
    return await _load_paper_detail(db, paper_id)


@router.post("/{paper_id}/finalize", response_model=PaperDetailResponse)
async def finalize_paper(
    paper_id: int,
    force_override: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperDetailResponse:
    paper = await db.get(QuestionPaper, paper_id)
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")

    summary = await PaperEngine(db).validate_paper(paper)
    paper.validation_summary = summary
    if not summary.get("ready") and not force_override:
        await db.commit()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Paper failed final validation: {'; '.join(summary.get('issues', []))}",
        )
    if force_override and current_user.role not in {UserRole.admin, UserRole.reviewer}:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Only Admin or Reviewer can override failed final paper checks.",
        )

    paper.status = PaperStatus.Finalized
    paper.approved_by = current_user.id
    await db.flush()

    doc_info = await DocumentGeneratorService(db).generate_documents(paper.id, current_user.id)
    db.add(
        AuditLog(
            entity_type="QuestionPaper",
            entity_id=paper.id,
            action="Paper_Finalized",
            performed_by=current_user.id,
            metadata_json={"version": paper.version, "pdf_hash": doc_info.get("pdf_hash")},
        )
    )
    await db.commit()
    return await _load_paper_detail(db, paper_id)


@router.post("/{paper_id}/documents")
async def generate_paper_documents(
    paper_id: int,
    template_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    paper = await db.get(QuestionPaper, paper_id)
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")
    if template_id is not None:
        paper.template_id = template_id
        await db.flush()
    info = await DocumentGeneratorService(db).generate_documents(paper_id, current_user.id)
    db.add(
        AuditLog(
            entity_type="QuestionPaper",
            entity_id=paper.id,
            action="Documents_Generated",
            performed_by=current_user.id,
            metadata_json=info,
        )
    )
    await db.commit()
    return info


@router.get("/{paper_id}/download/{doc_type}")
async def download_paper_document(
    paper_id: int,
    doc_type: str,
    inline: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    paper = await db.get(QuestionPaper, paper_id)
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")
    doc_type_lower = doc_type.lower()
    if doc_type_lower not in {"docx", "pdf"}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "doc_type must be 'docx' or 'pdf'")

    path_str = paper.docx_path if doc_type_lower == "docx" else paper.pdf_path
    if not path_str or not Path(path_str).exists():
        # Auto-generate on demand if missing
        await DocumentGeneratorService(db).generate_documents(paper.id, paper.created_by)
        await db.refresh(paper)
        path_str = paper.docx_path if doc_type_lower == "docx" else paper.pdf_path

    if not path_str or not Path(path_str).exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Generated document file not found")

    file_path = Path(path_str)
    media_type = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        if doc_type_lower == "docx"
        else "application/pdf"
    )
    disposition = "inline" if (inline and doc_type_lower == "pdf") else "attachment"
    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        filename=file_path.name,
        headers={"Content-Disposition": f'{disposition}; filename="{file_path.name}"'},
    )


@router.delete("/{paper_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_paper(
    paper_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    paper = await db.get(QuestionPaper, paper_id)
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")
    await db.delete(paper)
    await db.commit()
