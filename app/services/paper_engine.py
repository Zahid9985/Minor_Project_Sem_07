from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import PaperBlueprint, Question
from app.models.enums import QuestionStatus
from app.schemas.schemas import BlueprintSection


class BlueprintConstraintError(ValueError):
    pass


class PaperEngine:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def generate(
        self,
        course_id: int,
        blueprint: PaperBlueprint,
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
            selected = self._solve_section(
                approved,
                section,
                excluded={question.id for _, _, question in output},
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
                f"{section.question_count} approved question(s)."
            )
        return selected
