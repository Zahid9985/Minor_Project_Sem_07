from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import (
    AuditLog,
    Course,
    CourseOutcome,
    Question,
    SystemSetting,
    Unit,
)
from app.models.enums import QuestionStatus
from app.schemas.schemas import AIValidationOutput, ValidationChecks
from app.services.ai_service import get_ai_provider
from app.services.duplicate_service import DuplicateService
from app.services.embedding_service import compute_local_embedding


async def load_ai_settings(db: AsyncSession) -> dict[str, Any]:
    setting = await db.get(SystemSetting, "ai_config")
    return dict(setting.value) if setting and isinstance(setting.value, dict) else {}


class QuestionValidationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def validate_question(
        self,
        question: Question,
        performed_by: int,
        auto_update_status: bool = True,
    ) -> AIValidationOutput:
        course = await self.db.get(Course, question.course_id)
        unit = await self.db.get(Unit, question.unit_id)
        co = await self.db.get(CourseOutcome, question.co_id)
        ai_cfg = await load_ai_settings(self.db)
        provider = get_ai_provider(ai_cfg)

        course_context = {
            "course_name": course.course_name if course else "",
            "course_code": course.course_code if course else "",
            "unit_title": unit.unit_title if unit else "",
            "topics": unit.topics if unit else [],
            "topic": question.topic,
            "co_code": co.co_code if co else "",
            "declared_bloom": question.bloom_level.value,
            "marks": question.marks,
            "difficulty": question.difficulty.value,
            "question_type": question.question_type.value,
        }
        co_description = co.description if co else ""

        # Ensure embedding exists
        if not question.embedding:
            question.embedding = compute_local_embedding(question.question_text)

        # 1. Run AI/NLP multi-check validation
        report = await provider.validate_question(
            question.question_text,
            course_context,
            co_description,
        )

        # 2. Run deterministic + vector duplicate detection
        threshold = float(ai_cfg.get("duplicate_similarity_threshold", 0.85))
        dup_info = await DuplicateService(self.db, threshold=threshold).check_duplicate(
            question.course_id,
            question.question_text,
            question.embedding,
            exclude_question_id=question.id,
        )

        is_duplicate = bool(dup_info.get("duplicate"))
        if is_duplicate and dup_info.get("kind") == "semantic" and dup_info.get("matched_text"):
            confirmed = await provider.verify_semantic_duplicate(
                question.question_text,
                str(dup_info["matched_text"]),
            )
            dup_info["ai_verified"] = confirmed
            if not confirmed:
                is_duplicate = False
                dup_info["duplicate"] = False

        issues = list(report.issues)
        checks = report.checks or ValidationChecks(
            grammar=True,
            syllabus_relevance=report.syllabus_relevant,
            co_alignment=report.co_aligned,
            bloom_alignment=report.detected_bloom == question.bloom_level.value,
            difficulty=True,
            marks_suitability=True,
            ambiguity=True,
            completeness=True,
            duplicate=True,
        )
        if is_duplicate:
            dup_kind = dup_info.get("kind", "semantic")
            matched_id = dup_info.get("question_id")
            score = dup_info.get("score")
            issues.append(
                f"Potential {dup_kind} duplicate detected with Question #{matched_id} (similarity={score})."
            )
            checks = ValidationChecks(**{**checks.model_dump(), "duplicate": False})

        final_valid = report.valid and not is_duplicate
        final_report = AIValidationOutput(
            valid=final_valid,
            detected_bloom=report.detected_bloom,
            confidence=report.confidence,
            syllabus_relevant=report.syllabus_relevant,
            co_aligned=report.co_aligned,
            checks=checks,
            issues=issues,
            recommendation=report.recommendation,
            suggested_rewrite=report.suggested_rewrite,
            duplicate_info=dup_info,
            ai_provider=report.ai_provider,
        )

        if auto_update_status:
            question.validation_report = final_report.model_dump()
            # Never blindly auto-approve AI_Generated questions without review,
            # mark as Under_Validation if valid so faculty can approve, or Approved if already Approved and still valid
            if final_valid:
                if question.status != QuestionStatus.Approved:
                    question.status = QuestionStatus.Under_Validation
            else:
                question.status = QuestionStatus.Invalid

            self.db.add(
                AuditLog(
                    entity_type="Question",
                    entity_id=question.id,
                    action="Validated_Valid" if final_valid else "Validated_Invalid",
                    performed_by=performed_by,
                    metadata_json={
                        "detected_bloom": final_report.detected_bloom,
                        "issues_count": len(issues),
                        "ai_provider": final_report.ai_provider,
                    },
                )
            )
            await self.db.commit()
            await self.db.refresh(question)

        return final_report

    async def generate_alternatives(
        self,
        question: Question,
        count: int,
        target_bloom: str | None = None,
        instruction: str | None = None,
    ) -> list[dict[str, Any]]:
        course = await self.db.get(Course, question.course_id)
        unit = await self.db.get(Unit, question.unit_id)
        co = await self.db.get(CourseOutcome, question.co_id)
        ai_cfg = await load_ai_settings(self.db)
        provider = get_ai_provider(ai_cfg)

        bloom_value = target_bloom or question.bloom_level.value
        constraints = {
            "course_name": course.course_name if course else "",
            "unit_title": unit.unit_title if unit else "",
            "topics": unit.topics if unit else [],
            "topic": question.topic,
            "co_code": co.co_code if co else "",
            "bloom_level": bloom_value,
            "marks": question.marks,
            "difficulty": question.difficulty.value,
            "instruction": instruction or "",
        }
        raw_candidates = await provider.generate_alternatives(
            question.question_text, count, constraints
        )

        # IMPORTANT (Section 9 & Hint 22): Every AI-generated question must pass through validation!
        validated_candidates: list[dict[str, Any]] = []
        for candidate_text in raw_candidates:
            course_context = {
                "course_name": course.course_name if course else "",
                "unit_title": unit.unit_title if unit else "",
                "topics": unit.topics if unit else [],
                "topic": question.topic,
                "co_code": co.co_code if co else "",
                "declared_bloom": bloom_value,
                "marks": question.marks,
                "difficulty": question.difficulty.value,
            }
            val = await provider.validate_question(
                candidate_text, course_context, co.description if co else ""
            )
            dup = await DuplicateService(self.db).check_duplicate(
                question.course_id,
                candidate_text,
                compute_local_embedding(candidate_text),
                exclude_question_id=question.id,
            )
            val_dict = val.model_dump()
            val_dict["duplicate_info"] = dup
            if dup.get("duplicate"):
                val_dict["valid"] = False
                val_dict["issues"] = list(val_dict["issues"]) + [
                    f"Matches existing question #{dup.get('question_id')}."
                ]
            validated_candidates.append(
                {
                    "question_text": candidate_text,
                    "bloom_level": bloom_value,
                    "marks": question.marks,
                    "validation": AIValidationOutput.model_validate(val_dict),
                }
            )
        return validated_candidates
