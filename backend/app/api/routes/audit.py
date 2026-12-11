from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.security import get_current_user, require_roles
from app.db.session import get_db
from app.models.entities import (
    AuditLog,
    Course,
    PaperBlueprint,
    PaperTemplate,
    Question,
    QuestionPaper,
    SystemSetting,
    User,
)
from app.models.enums import UserRole
from app.schemas.schemas import AISettingsPayload, AuditLogResponse

router = APIRouter(tags=["audit-and-settings"])


@router.get("/audit", response_model=list[AuditLogResponse])
async def list_audit_logs(
    entity_type: str | None = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogResponse]:
    stmt = (
        select(AuditLog)
        .options(selectinload(AuditLog.performer))
        .order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
        .limit(limit)
    )
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    rows = list((await db.execute(stmt)).scalars())
    return [
        AuditLogResponse(
            id=r.id,
            entity_type=r.entity_type,
            entity_id=r.entity_id,
            action=r.action,
            performed_by=r.performed_by,
            performer_name=r.performer.name if r.performer else None,
            metadata_json=r.metadata_json,
            timestamp=r.timestamp,
        )
        for r in rows
    ]


@router.get("/dashboard/stats")
async def get_dashboard_stats(db: AsyncSession = Depends(get_db)) -> dict[str, object]:
    total_courses = await db.scalar(select(func.count(Course.id))) or 0
    total_questions = await db.scalar(select(func.count(Question.id))) or 0
    total_blueprints = await db.scalar(select(func.count(PaperBlueprint.id))) or 0
    total_papers = await db.scalar(select(func.count(QuestionPaper.id))) or 0
    total_templates = await db.scalar(select(func.count(PaperTemplate.id))) or 0

    questions = list((await db.execute(select(Question))).scalars())
    status_breakdown: dict[str, int] = {}
    bloom_breakdown: dict[str, int] = {}
    for q in questions:
        status_breakdown[q.status.value] = status_breakdown.get(q.status.value, 0) + 1
        bloom_breakdown[q.bloom_level.value] = bloom_breakdown.get(q.bloom_level.value, 0) + 1

    papers = list((await db.execute(select(QuestionPaper))).scalars())
    paper_status_breakdown: dict[str, int] = {}
    for p in papers:
        paper_status_breakdown[p.status.value] = paper_status_breakdown.get(p.status.value, 0) + 1

    return {
        "counts": {
            "courses": total_courses,
            "questions": total_questions,
            "approved_questions": status_breakdown.get("Approved", 0),
            "invalid_questions": status_breakdown.get("Invalid", 0),
            "blueprints": total_blueprints,
            "papers": total_papers,
            "templates": total_templates,
        },
        "question_status": status_breakdown,
        "bloom_distribution": bloom_breakdown,
        "paper_status": paper_status_breakdown,
    }


@router.get("/settings/ai")
async def get_ai_settings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    defaults = get_settings()
    row = await db.get(SystemSetting, "ai_config")
    val = dict(row.value) if row and isinstance(row.value, dict) else {}
    return {
        "ai_provider_mode": val.get("ai_provider_mode", defaults.ai_provider_mode),
        "duplicate_similarity_threshold": val.get(
            "duplicate_similarity_threshold", defaults.duplicate_similarity_threshold
        ),
        "openai_model": val.get("openai_model", defaults.openai_model),
        "gemini_model": val.get("gemini_model", defaults.gemini_model),
        "has_openai_key": bool(val.get("openai_api_key") or defaults.openai_api_key),
        "has_gemini_key": bool(val.get("gemini_api_key") or defaults.gemini_api_key),
    }


@router.put("/settings/ai")
async def update_ai_settings(
    payload: AISettingsPayload,
    current_user: User = Depends(require_roles(UserRole.admin, UserRole.faculty)),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    row = await db.get(SystemSetting, "ai_config")
    existing = dict(row.value) if row and isinstance(row.value, dict) else {}
    new_val = {
        **existing,
        "ai_provider_mode": payload.ai_provider_mode,
        "duplicate_similarity_threshold": payload.duplicate_similarity_threshold,
        "openai_model": payload.openai_model,
        "gemini_model": payload.gemini_model,
    }
    if payload.openai_api_key:
        new_val["openai_api_key"] = payload.openai_api_key
    if payload.gemini_api_key:
        new_val["gemini_api_key"] = payload.gemini_api_key

    if row is None:
        row = SystemSetting(key="ai_config", value=new_val)
        db.add(row)
    else:
        row.value = new_val

    db.add(
        AuditLog(
            entity_type="SystemSetting",
            entity_id=1,
            action="AI_Settings_Updated",
            performed_by=current_user.id,
            metadata_json={
                "ai_provider_mode": payload.ai_provider_mode,
                "duplicate_similarity_threshold": payload.duplicate_similarity_threshold,
            },
        )
    )
    await db.commit()
    return await get_ai_settings(current_user=current_user, db=db)
