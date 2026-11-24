from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.entities import Course, PaperBlueprint
from app.schemas.schemas import BlueprintCreate, BlueprintResponse

router = APIRouter(prefix="/blueprints", tags=["blueprints"])


@router.post("", response_model=BlueprintResponse, status_code=status.HTTP_201_CREATED)
async def create_blueprint(
    payload: BlueprintCreate,
    db: AsyncSession = Depends(get_db),
) -> PaperBlueprint:
    if await db.get(Course, payload.course_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    blueprint = PaperBlueprint(
        course_id=payload.course_id,
        title=payload.title,
        exam_type=payload.exam_type,
        total_marks=payload.total_marks,
        duration_minutes=payload.duration_minutes,
        structure=payload.structure.model_dump(mode="json"),
    )
    db.add(blueprint)
    await db.commit()
    await db.refresh(blueprint)
    return blueprint


@router.get("", response_model=list[BlueprintResponse])
async def list_blueprints(
    course_id: int | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[PaperBlueprint]:
    statement = select(PaperBlueprint).order_by(PaperBlueprint.id)
    if course_id is not None:
        statement = statement.where(PaperBlueprint.course_id == course_id)
    result = await db.execute(statement)
    return list(result.scalars())


@router.get("/{blueprint_id}", response_model=BlueprintResponse)
async def get_blueprint(
    blueprint_id: int,
    db: AsyncSession = Depends(get_db),
) -> PaperBlueprint:
    blueprint = await db.get(PaperBlueprint, blueprint_id)
    if blueprint is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Blueprint not found")
    return blueprint
