from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user, require_roles
from app.db.session import get_db
from app.models.entities import AuditLog, Course, CourseOutcome, Unit, User
from app.models.enums import UserRole
from app.schemas.schemas import (
    CourseCreate,
    CourseOutcomeCreate,
    CourseOutcomeResponse,
    CourseResponse,
    CourseUpdate,
    UnitCreate,
    UnitResponse,
)

router = APIRouter(prefix="/courses", tags=["courses"])


@router.post("", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CourseCreate,
    current_user: User = Depends(require_roles(UserRole.admin, UserRole.faculty)),
    db: AsyncSession = Depends(get_db),
) -> Course:
    existing = await db.scalar(select(Course).where(Course.course_code == payload.course_code))
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Course code already exists")
    course = Course(**payload.model_dump(), created_by=current_user.id)
    db.add(course)
    await db.flush()
    db.add(
        AuditLog(
            entity_type="Course",
            entity_id=course.id,
            action="Course_Created",
            performed_by=current_user.id,
            metadata_json={"course_code": course.course_code},
        )
    )
    await db.commit()
    await db.refresh(course)
    return course


@router.get("", response_model=list[CourseResponse])
async def list_courses(db: AsyncSession = Depends(get_db)) -> list[Course]:
    result = await db.execute(select(Course).order_by(Course.id))
    return list(result.scalars())


@router.get("/{course_id}", response_model=CourseResponse)
async def get_course(course_id: int, db: AsyncSession = Depends(get_db)) -> Course:
    course = await db.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    return course


@router.patch("/{course_id}", response_model=CourseResponse)
async def update_course(
    course_id: int,
    payload: CourseUpdate,
    current_user: User = Depends(require_roles(UserRole.admin, UserRole.faculty)),
    db: AsyncSession = Depends(get_db),
) -> Course:
    course = await db.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(course, field, value)
    db.add(
        AuditLog(
            entity_type="Course",
            entity_id=course.id,
            action="Course_Updated",
            performed_by=current_user.id,
            metadata_json=payload.model_dump(exclude_unset=True, mode="json"),
        )
    )
    await db.commit()
    await db.refresh(course)
    return course


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(
    course_id: int,
    current_user: User = Depends(require_roles(UserRole.admin)),
    db: AsyncSession = Depends(get_db),
) -> None:
    course = await db.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    await db.delete(course)
    await db.commit()


@router.post("/{course_id}/outcomes", response_model=CourseOutcomeResponse, status_code=status.HTTP_201_CREATED)
async def create_outcome(
    course_id: int,
    payload: CourseOutcomeCreate,
    current_user: User = Depends(require_roles(UserRole.admin, UserRole.faculty)),
    db: AsyncSession = Depends(get_db),
) -> CourseOutcome:
    if await db.get(Course, course_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    outcome = CourseOutcome(course_id=course_id, **payload.model_dump())
    db.add(outcome)
    await db.commit()
    await db.refresh(outcome)
    return outcome


@router.get("/{course_id}/outcomes", response_model=list[CourseOutcomeResponse])
async def list_outcomes(
    course_id: int,
    db: AsyncSession = Depends(get_db),
) -> list[CourseOutcome]:
    result = await db.execute(
        select(CourseOutcome)
        .where(CourseOutcome.course_id == course_id)
        .order_by(CourseOutcome.co_code)
    )
    return list(result.scalars())


@router.delete("/{course_id}/outcomes/{co_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_outcome(
    course_id: int,
    co_id: int,
    current_user: User = Depends(require_roles(UserRole.admin, UserRole.faculty)),
    db: AsyncSession = Depends(get_db),
) -> None:
    co = await db.get(CourseOutcome, co_id)
    if co is None or co.course_id != course_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course outcome not found")
    await db.delete(co)
    await db.commit()


@router.post("/{course_id}/units", response_model=UnitResponse, status_code=status.HTTP_201_CREATED)
async def create_unit(
    course_id: int,
    payload: UnitCreate,
    current_user: User = Depends(require_roles(UserRole.admin, UserRole.faculty)),
    db: AsyncSession = Depends(get_db),
) -> Unit:
    if await db.get(Course, course_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    unit = Unit(course_id=course_id, **payload.model_dump())
    db.add(unit)
    await db.commit()
    await db.refresh(unit)
    return unit


@router.get("/{course_id}/units", response_model=list[UnitResponse])
async def list_units(course_id: int, db: AsyncSession = Depends(get_db)) -> list[Unit]:
    result = await db.execute(
        select(Unit).where(Unit.course_id == course_id).order_by(Unit.unit_number)
    )
    return list(result.scalars())


@router.delete("/{course_id}/units/{unit_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_unit(
    course_id: int,
    unit_id: int,
    current_user: User = Depends(require_roles(UserRole.admin, UserRole.faculty)),
    db: AsyncSession = Depends(get_db),
) -> None:
    unit = await db.get(Unit, unit_id)
    if unit is None or unit.course_id != course_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unit not found")
    await db.delete(unit)
    await db.commit()
