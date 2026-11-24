import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.entities import Question
from app.models.enums import QuestionStatus


def normalize_question_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s]", "", text)
    return text.strip()


class DuplicateService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.threshold = get_settings().duplicate_similarity_threshold

    async def find_exact_duplicate(
        self,
        course_id: int,
        question_text: str,
    ) -> Question | None:
        normalized = normalize_question_text(question_text)
        result = await self.session.execute(
            select(Question).where(
                Question.course_id == course_id,
                Question.status != QuestionStatus.Rejected,
            )
        )
        for question in result.scalars():
            if normalize_question_text(question.question_text) == normalized:
                return question
        return None

    async def find_semantic_duplicate(
        self,
        course_id: int,
        embedding: list[float],
        threshold: float | None = None,
    ) -> tuple[Question, float] | None:
        effective_threshold = threshold if threshold is not None else self.threshold
        cosine_distance = Question.embedding.cosine_distance(embedding)
        similarity = 1.0 - cosine_distance
        result = await self.session.execute(
            select(Question, similarity.label("similarity"))
            .where(
                Question.course_id == course_id,
                Question.embedding.is_not(None),
                Question.status != QuestionStatus.Rejected,
                similarity >= effective_threshold,
            )
            .order_by(cosine_distance)
            .limit(1)
        )
        row = result.first()
        if row is None:
            return None
        question, score = row
        return question, float(score)

    async def check_duplicate(
        self,
        course_id: int,
        question_text: str,
        embedding: list[float] | None = None,
    ) -> dict[str, object]:
        exact = await self.find_exact_duplicate(course_id, question_text)
        if exact is not None:
            return {
                "kind": "exact",
                "duplicate": True,
                "question_id": exact.id,
                "score": 1.0,
            }

        if embedding is not None:
            semantic = await self.find_semantic_duplicate(course_id, embedding)
            if semantic is not None:
                question, score = semantic
                return {
                    "kind": "semantic",
                    "duplicate": True,
                    "question_id": question.id,
                    "score": score,
                }

        return {"kind": "none", "duplicate": False, "question_id": None, "score": None}
