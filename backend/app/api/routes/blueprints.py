from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.entities import AuditLog, Course, PaperBlueprint, User
from app.schemas.schemas import BlueprintCreate, BlueprintResponse

router = APIRouter(prefix="/blueprints", tags=["blueprints"])


def _validate_blueprint_totals(payload: BlueprintCreate) -> None:
    computed_total = sum(
        sec.question_count * sec.marks_per_question for sec in payload.structure.sections
    )
    if computed_total != payload.total_marks:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Blueprint section marks sum ({computed_total}) does not match declared total marks ({payload.total_marks}).",
        )


@router.post("", response_model=BlueprintResponse, status_code=status.HTTP_201_CREATED)
async def create_blueprint(
    payload: BlueprintCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperBlueprint:
    if await db.get(Course, payload.course_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    _validate_blueprint_totals(payload)

    blueprint = PaperBlueprint(
        course_id=payload.course_id,
        title=payload.title,
        exam_type=payload.exam_type,
        total_marks=payload.total_marks,
        duration_minutes=payload.duration_minutes,
        structure=payload.structure.model_dump(mode="json"),
    )
    db.add(blueprint)
    await db.flush()
    db.add(
        AuditLog(
            entity_type="Blueprint",
            entity_id=blueprint.id,
            action="Blueprint_Created",
            performed_by=current_user.id,
            metadata_json={"title": blueprint.title, "total_marks": blueprint.total_marks},
        )
    )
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


@router.put("/{blueprint_id}", response_model=BlueprintResponse)
async def update_blueprint(
    blueprint_id: int,
    payload: BlueprintCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperBlueprint:
    blueprint = await db.get(PaperBlueprint, blueprint_id)
    if blueprint is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Blueprint not found")
    _validate_blueprint_totals(payload)

    blueprint.course_id = payload.course_id
    blueprint.title = payload.title
    blueprint.exam_type = payload.exam_type
    blueprint.total_marks = payload.total_marks
    blueprint.duration_minutes = payload.duration_minutes
    blueprint.structure = payload.structure.model_dump(mode="json")
    await db.commit()
    await db.refresh(blueprint)
    return blueprint


@router.delete("/{blueprint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_blueprint(
    blueprint_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    blueprint = await db.get(PaperBlueprint, blueprint_id)
    if blueprint is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Blueprint not found")
    await db.delete(blueprint)
    await db.commit()
