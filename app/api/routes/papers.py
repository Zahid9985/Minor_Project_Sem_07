from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.entities import PaperBlueprint, PaperQuestion, QuestionPaper
from app.models.enums import PaperStatus
from app.schemas.schemas import PaperCreate, PaperResponse
from app.services.paper_engine import BlueprintConstraintError, PaperEngine

router = APIRouter(prefix="/papers", tags=["papers"])


@router.post("/generate", response_model=PaperResponse, status_code=status.HTTP_201_CREATED)
async def generate_paper(
    payload: PaperCreate,
    x_user_id: int = Header(..., alias="X-User-ID"),
    db: AsyncSession = Depends(get_db),
) -> QuestionPaper:
    blueprint = await db.get(PaperBlueprint, payload.blueprint_id)
    if blueprint is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Blueprint not found")
    if blueprint.course_id != payload.course_id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Blueprint belongs to a different course",
        )

    try:
        selected = await PaperEngine(db).generate(payload.course_id, blueprint)
    except BlueprintConstraintError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    paper = QuestionPaper(
        course_id=payload.course_id,
        blueprint_id=payload.blueprint_id,
        academic_year=payload.academic_year,
        status=PaperStatus.Draft,
        validation_summary={"valid": True, "total_marks": blueprint.total_marks},
        created_by=x_user_id,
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
            )
        )
    await db.commit()
    await db.refresh(paper)
    return paper


@router.get("", response_model=list[PaperResponse])
async def list_papers(db: AsyncSession = Depends(get_db)) -> list[QuestionPaper]:
    result = await db.execute(select(QuestionPaper).order_by(QuestionPaper.id))
    return list(result.scalars())


@router.get("/{paper_id}", response_model=PaperResponse)
async def get_paper(paper_id: int, db: AsyncSession = Depends(get_db)) -> QuestionPaper:
    paper = await db.get(QuestionPaper, paper_id)
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")
    return paper


@router.post("/{paper_id}/finalize", response_model=PaperResponse)
async def finalize_paper(
    paper_id: int,
    x_user_id: int = Header(..., alias="X-User-ID"),
    db: AsyncSession = Depends(get_db),
) -> QuestionPaper:
    paper = await db.get(QuestionPaper, paper_id)
    if paper is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")
    paper.status = PaperStatus.Finalized
    paper.approved_by = x_user_id
    await db.commit()
    await db.refresh(paper)
    return paper
