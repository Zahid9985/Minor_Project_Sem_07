from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.entities import Course, CourseOutcome, Unit
from app.schemas.schemas import (
    CourseCreate,
    CourseOutcomeCreate,
    CourseOutcomeResponse,
    CourseResponse,
    UnitCreate,
    UnitResponse,
)

router = APIRouter(prefix="/courses", tags=["courses"])


@router.post("", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CourseCreate,
    x_user_id: int = Header(..., alias="X-User-ID"),
    db: AsyncSession = Depends(get_db),
) -> Course:
    course = Course(**payload.model_dump(), created_by=x_user_id)
    db.add(course)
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


@router.post("/{course_id}/outcomes", response_model=CourseOutcomeResponse)
async def create_outcome(
    course_id: int,
    payload: CourseOutcomeCreate,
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


@router.post("/{course_id}/units", response_model=UnitResponse)
async def create_unit(
    course_id: int,
    payload: UnitCreate,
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
