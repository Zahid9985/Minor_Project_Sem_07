from pathlib import Path
import shutil

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.entities import AuditLog, PaperTemplate, User
from app.schemas.schemas import TemplateCreate, TemplateResponse

router = APIRouter(prefix="/templates", tags=["templates"])


@router.get("", response_model=list[TemplateResponse])
async def list_templates(db: AsyncSession = Depends(get_db)) -> list[PaperTemplate]:
    result = await db.execute(
        select(PaperTemplate).order_by(PaperTemplate.is_default.desc(), PaperTemplate.id)
    )
    return list(result.scalars())


@router.post("", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    payload: TemplateCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperTemplate:
    if payload.is_default:
        await db.execute(update(PaperTemplate).values(is_default=False))
    tpl = PaperTemplate(**payload.model_dump(), created_by=current_user.id)
    db.add(tpl)
    await db.flush()
    db.add(
        AuditLog(
            entity_type="PaperTemplate",
            entity_id=tpl.id,
            action="Template_Created",
            performed_by=current_user.id,
            metadata_json={"name": tpl.name},
        )
    )
    await db.commit()
    await db.refresh(tpl)
    return tpl


@router.put("/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: int,
    payload: TemplateCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperTemplate:
    tpl = await db.get(PaperTemplate, template_id)
    if tpl is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found")
    if payload.is_default:
        await db.execute(update(PaperTemplate).values(is_default=False))
    for field, value in payload.model_dump().items():
        setattr(tpl, field, value)
    await db.commit()
    await db.refresh(tpl)
    return tpl


@router.post("/{template_id}/logo", response_model=TemplateResponse)
async def upload_template_logo(
    template_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperTemplate:
    tpl = await db.get(PaperTemplate, template_id)
    if tpl is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found")
    tpl_dir = get_settings().storage_path / "templates"
    tpl_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "logo.png").suffix or ".png"
    dest = tpl_dir / f"logo_tpl_{template_id}{ext}"
    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    tpl.logo_path = str(dest)
    await db.commit()
    await db.refresh(tpl)
    return tpl


@router.post("/{template_id}/docx", response_model=TemplateResponse)
async def upload_template_docx(
    template_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaperTemplate:
    tpl = await db.get(PaperTemplate, template_id)
    if tpl is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found")
    tpl_dir = get_settings().storage_path / "templates"
    tpl_dir.mkdir(parents=True, exist_ok=True)
    dest = tpl_dir / f"custom_tpl_{template_id}.docx"
    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    tpl.docx_template_path = str(dest)
    await db.commit()
    await db.refresh(tpl)
    return tpl


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    tpl = await db.get(PaperTemplate, template_id)
    if tpl is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found")
    await db.delete(tpl)
    await db.commit()
