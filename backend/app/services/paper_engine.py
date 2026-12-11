from collections import Counter
from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import (
    Course,
    CourseOutcome,
    PaperBlueprint,
    PaperQuestion,
    Question,
    QuestionPaper,
    QuestionVersion,
    Unit,
)
from app.models.enums import BloomLevel, QuestionStatus
from app.schemas.schemas import BlueprintSection
from app.services.ai_service import get_ai_provider
from app.services.duplicate_service import normalize_question_text
from app.services.embedding_service import compute_local_embedding, cosine_similarity
from app.services.question_validation_service import load_ai_settings


class BlueprintConstraintError(ValueError):
    pass


class PaperEngine:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def generate(
        self,
        course_id: int,
        blueprint: PaperBlueprint,
        allow_ai_gap_fill: bool = False,
        performed_by: int = 1,
    ) -> list[tuple[str, int, Question]]:
        structure = blueprint.structure
        sections = structure.get("sections") if isinstance(structure, dict) else None
        if not sections:
            raise BlueprintConstraintError("Blueprint structure has no sections.")

        result = await self.session.execute(
            select(Question)
            .where(
                Question.course_id == course_id,
                Question.status == QuestionStatus.Approved,
            )
            .options(
                selectinload(Question.course_outcome),
                selectinload(Question.unit),
            )
        )
        approved = list(result.scalars())

        output: list[tuple[str, int, Question]] = []
        order = 1
        for raw_section in sections:
            section = BlueprintSection.model_validate(raw_section)
            try:
                selected = self._solve_section(
                    approved,
                    section,
                    excluded={question.id for _, _, question in output},
                )
            except BlueprintConstraintError:
                if not allow_ai_gap_fill:
                    raise
                selected = await self._fill_section_with_ai(
                    course_id=course_id,
                    section=section,
                    approved=approved,
                    excluded={question.id for _, _, question in output},
                    performed_by=performed_by,
                )

            for question in selected:
                output.append((section.name, order, question))
                order += 1

        total_marks = sum(question.marks for _, _, question in output)
        if total_marks != blueprint.total_marks:
            raise BlueprintConstraintError(
                f"Generated marks {total_marks} do not equal blueprint "
                f"total {blueprint.total_marks}."
            )
        return output

    async def _fill_section_with_ai(
        self,
        course_id: int,
        section: BlueprintSection,
        approved: list[Question],
        excluded: set[int],
        performed_by: int,
    ) -> list[Question]:
        """Preferentially select approved questions, then generate & validate only missing slots."""
        pool = [
            q
            for q in approved
            if q.id not in excluded
            and q.marks == section.marks_per_question
            and (not section.allowed_bloom_levels or q.bloom_level in section.allowed_bloom_levels)
            and (not section.question_types or q.question_type in section.question_types)
            and (section.difficulty is None or q.difficulty == section.difficulty)
        ]
        chosen = pool[: section.question_count]
        missing_count = section.question_count - len(chosen)
        if missing_count <= 0:
            return chosen

        units = list(
            (await self.session.execute(select(Unit).where(Unit.course_id == course_id).order_by(Unit.unit_number))).scalars()
        )
        outcomes = list(
            (await self.session.execute(select(CourseOutcome).where(CourseOutcome.course_id == course_id).order_by(CourseOutcome.co_code))).scalars()
        )
        course = await self.session.get(Course, course_id)
        if not units or not outcomes:
            raise BlueprintConstraintError("Course must have at least one Unit and Course Outcome for AI gap fill.")

        ai_cfg = await load_ai_settings(self.session)
        provider = get_ai_provider(ai_cfg)
        target_bloom = section.allowed_bloom_levels[0] if section.allowed_bloom_levels else BloomLevel.Understand
        target_qtype = section.question_types[0] if section.question_types else (
            pool[0].question_type if pool else QuestionStatus  # fallback handled below
        )
        from app.models.enums import Difficulty, QuestionType
        q_type = section.question_types[0] if section.question_types else (
            QuestionType.Short if section.marks_per_question <= 2 else QuestionType.Descriptive
        )
        difficulty = section.difficulty or (
            Difficulty.Easy if section.marks_per_question <= 2 else (Difficulty.Hard if section.marks_per_question >= 8 else Difficulty.Medium)
        )

        for idx in range(missing_count):
            unit = units[idx % len(units)]
            co = outcomes[idx % len(outcomes)]
            topic = unit.topics[idx % len(unit.topics)] if unit.topics else unit.unit_title
            candidates = await provider.generate_alternatives(
                f"Generate a {section.marks_per_question}-mark question on {topic}",
                1,
                {
                    "course_name": course.course_name if course else "",
                    "unit_title": unit.unit_title,
                    "topics": unit.topics,
                    "topic": topic,
                    "co_code": co.co_code,
                    "bloom_level": target_bloom.value,
                    "marks": section.marks_per_question,
                    "difficulty": difficulty.value,
                },
            )
            q_text = candidates[0]
            val = await provider.validate_question(
                q_text,
                {
                    "course_name": course.course_name if course else "",
                    "unit_title": unit.unit_title,
                    "topics": unit.topics,
                    "topic": topic,
                    "co_code": co.co_code,
                    "declared_bloom": target_bloom.value,
                    "marks": section.marks_per_question,
                    "difficulty": difficulty.value,
                },
                co.description,
            )
            new_q = Question(
                course_id=course_id,
                unit_id=unit.id,
                co_id=co.id,
                topic=topic,
                question_text=q_text,
                marks=section.marks_per_question,
                question_type=q_type,
                bloom_level=target_bloom,
                difficulty=difficulty,
                keywords=[topic],
                source="AI_Generated",
                status=QuestionStatus.AI_Corrected if not val.valid else QuestionStatus.Approved,
                validation_report=val.model_dump(),
                embedding=compute_local_embedding(q_text),
                version=1,
                created_by=performed_by,
                approved_by=performed_by if val.valid else None,
            )
            self.session.add(new_q)
            await self.session.flush()
            self.session.add(
                QuestionVersion(
                    question_id=new_q.id,
                    version_number=1,
                    question_text=q_text,
                    bloom_level=target_bloom.value,
                    marks=section.marks_per_question,
                    change_reason="AI_Generated_GapFill",
                    ai_model=val.ai_provider,
                    changed_by=performed_by,
                )
            )
            await self.session.refresh(new_q, attribute_names=["course_outcome", "unit"])
            chosen.append(new_q)
            approved.append(new_q)

        return chosen

    def _solve_section(
        self,
        candidates: Sequence[Question],
        section: BlueprintSection,
        excluded: set[int],
    ) -> list[Question]:
        pool = [
            question
            for question in candidates
            if question.id not in excluded
            and question.marks == section.marks_per_question
            and (not section.allowed_bloom_levels or question.bloom_level in section.allowed_bloom_levels)
            and (not section.question_types or question.question_type in section.question_types)
            and (section.difficulty is None or question.difficulty == section.difficulty)
        ]
        pool.sort(key=lambda question: question.id)

        co_remaining = dict(section.co_distribution)
        unit_remaining = dict(section.unit_distribution)

        def matches_distributions(question: Question) -> bool:
            co_key = question.course_outcome.co_code
            unit_key = str(question.unit.unit_number)
            co_allowed = not co_remaining or co_remaining.get(co_key, 0) > 0
            unit_allowed = not unit_remaining or unit_remaining.get(unit_key, 0) > 0
            return co_allowed and unit_allowed

        def distribute(
            index: int,
            chosen: list[Question],
        ) -> list[Question] | None:
            if len(chosen) == section.question_count:
                if any(value > 0 for value in co_remaining.values()):
                    return None
                if any(value > 0 for value in unit_remaining.values()):
                    return None
                return chosen

            for candidate_index in range(index, len(pool)):
                question = pool[candidate_index]
                if not matches_distributions(question):
                    continue

                co_key = question.course_outcome.co_code
                unit_key = str(question.unit.unit_number)
                co_changed = co_key in co_remaining and co_remaining[co_key] > 0
                unit_changed = unit_key in unit_remaining and unit_remaining[unit_key] > 0
                if co_changed:
                    co_remaining[co_key] -= 1
                if unit_changed:
                    unit_remaining[unit_key] -= 1

                result = distribute(candidate_index + 1, chosen + [question])
                if result is not None:
                    return result

                if co_changed:
                    co_remaining[co_key] += 1
                if unit_changed:
                    unit_remaining[unit_key] += 1

            return None

        selected = distribute(0, [])
        if selected is None:
            raise BlueprintConstraintError(
                f"Could not satisfy section '{section.name}' with "
                f"{section.question_count} approved {section.marks_per_question}-mark question(s) "
                f"(found {len(pool)} matching candidates in Approved Question Bank)."
            )
        return selected

    async def validate_paper(self, paper: QuestionPaper) -> dict[str, Any]:
        """Compute full deterministic Paper Quality Dashboard report (Hint 14 & Section 13)."""
        blueprint = await self.session.get(PaperBlueprint, paper.blueprint_id)
        rows = list(
            (
                await self.session.execute(
                    select(PaperQuestion)
                    .where(PaperQuestion.paper_id == paper.id)
                    .order_by(PaperQuestion.question_order)
                    .options(
                        selectinload(PaperQuestion.question).selectinload(Question.course_outcome),
                        selectinload(PaperQuestion.question).selectinload(Question.unit),
                    )
                )
            ).scalars()
        )
        all_units = list(
            (await self.session.execute(select(Unit).where(Unit.course_id == paper.course_id))).scalars()
        )

        expected_marks = blueprint.total_marks if blueprint else 0
        sections_raw = (blueprint.structure or {}).get("sections", []) if blueprint else []
        expected_count = sum(int(s.get("question_count", 0)) for s in sections_raw)

        actual_marks = sum(pq.marks for pq in rows)
        actual_count = len(rows)

        co_counts: Counter[str] = Counter()
        bloom_counts: Counter[str] = Counter()
        unit_counts: Counter[str] = Counter()
        difficulty_counts: Counter[str] = Counter()
        unapproved_ids: list[int] = []

        for pq in rows:
            q = pq.question
            co_counts[q.course_outcome.co_code if q.course_outcome else "Unknown"] += 1
            bloom_counts[q.bloom_level.value] += 1
            unit_counts[f"Unit {q.unit.unit_number}" if q.unit else "Unknown"] += 1
            difficulty_counts[q.difficulty.value] += 1
            if q.status != QuestionStatus.Approved:
                unapproved_ids.append(q.id)

        # Pairwise Exact + Semantic Duplicate check within the paper
        ai_cfg = await load_ai_settings(self.session)
        dup_threshold = float(ai_cfg.get("duplicate_similarity_threshold", 0.85))
        duplicate_pairs: list[dict[str, Any]] = []
        for i in range(len(rows)):
            q1 = rows[i].question
            e1 = q1.embedding or compute_local_embedding(q1.question_text)
            n1 = normalize_question_text(q1.question_text)
            for j in range(i + 1, len(rows)):
                q2 = rows[j].question
                n2 = normalize_question_text(q2.question_text)
                if n1 == n2:
                    duplicate_pairs.append({
                        "kind": "exact",
                        "order_a": rows[i].question_order,
                        "order_b": rows[j].question_order,
                        "question_a_id": q1.id,
                        "question_b_id": q2.id,
                        "score": 1.0,
                    })
                    continue
                e2 = q2.embedding or compute_local_embedding(q2.question_text)
                sim = cosine_similarity(e1, e2)
                if sim >= dup_threshold:
                    duplicate_pairs.append({
                        "kind": "semantic",
                        "order_a": rows[i].question_order,
                        "order_b": rows[j].question_order,
                        "question_a_id": q1.id,
                        "question_b_id": q2.id,
                        "score": round(sim, 3),
                    })

        # Blueprint section compliance checks
        section_issues: list[str] = []
        by_section: dict[str, list[PaperQuestion]] = {}
        for pq in rows:
            by_section.setdefault(pq.section_name, []).append(pq)
        for s_raw in sections_raw:
            sec = BlueprintSection.model_validate(s_raw)
            sec_items = by_section.get(sec.name, [])
            if len(sec_items) != sec.question_count:
                section_issues.append(
                    f"{sec.name}: expected {sec.question_count} questions, found {len(sec_items)}"
                )
            for pq in sec_items:
                if pq.marks != sec.marks_per_question:
                    section_issues.append(
                        f"Q{pq.question_order} ({sec.name}) has {pq.marks} marks, expected {sec.marks_per_question}"
                    )
                if sec.allowed_bloom_levels and pq.question.bloom_level not in sec.allowed_bloom_levels:
                    section_issues.append(
                        f"Q{pq.question_order} Bloom '{pq.question.bloom_level.value}' not allowed in {sec.name}"
                    )

        marks_ok = actual_marks == expected_marks
        count_ok = actual_count == expected_count
        duplicates_ok = len(duplicate_pairs) == 0
        all_approved_ok = len(unapproved_ids) == 0
        blueprint_ok = len(section_issues) == 0
        syllabus_ok = len(unit_counts) >= min(len(all_units), 1)

        issues: list[str] = []
        if not marks_ok:
            issues.append(f"Total marks mismatch: {actual_marks} / {expected_marks}")
        if not count_ok:
            issues.append(f"Question count mismatch: {actual_count} / {expected_count}")
        if not duplicates_ok:
            issues.append(f"{len(duplicate_pairs)} duplicate or semantically similar question pair(s) found")
        if not all_approved_ok:
            issues.append(f"{len(unapproved_ids)} question(s) are not in Approved status")
        issues.extend(section_issues)

        ready = marks_ok and count_ok and duplicates_ok and all_approved_ok and blueprint_ok and actual_count > 0

        summary = {
            "ready": ready,
            "valid": ready,
            "total_marks": {"actual": actual_marks, "expected": expected_marks, "valid": marks_ok},
            "question_count": {"actual": actual_count, "expected": expected_count, "valid": count_ok},
            "co_distribution": dict(sorted(co_counts.items())),
            "bloom_distribution": dict(bloom_counts),
            "unit_distribution": dict(sorted(unit_counts.items())),
            "difficulty_distribution": dict(difficulty_counts),
            "syllabus_coverage": {
                "covered_units": len(unit_counts),
                "total_units": len(all_units),
                "valid": syllabus_ok,
            },
            "duplicate_check": {"valid": duplicates_ok, "pairs": duplicate_pairs},
            "question_validation": {"valid": all_approved_ok, "unapproved_ids": unapproved_ids},
            "blueprint_compliance": {"valid": blueprint_ok, "issues": section_issues},
            "issues": issues,
        }
        return summary
