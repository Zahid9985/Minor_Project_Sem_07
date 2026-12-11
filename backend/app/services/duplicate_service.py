import re
import unicodedata

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.entities import Question
from app.models.enums import QuestionStatus
from app.services.embedding_service import compute_local_embedding, cosine_similarity


def normalize_question_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s]", "", text)
    return text.strip()


class DuplicateService:
    def __init__(self, session: AsyncSession, threshold: float | None = None):
        self.session = session
        self.threshold = threshold if threshold is not None else get_settings().duplicate_similarity_threshold

    async def find_exact_duplicate(
        self,
        course_id: int,
        question_text: str,
        exclude_question_id: int | None = None,
    ) -> Question | None:
        normalized = normalize_question_text(question_text)
        stmt = select(Question).where(
            Question.course_id == course_id,
            Question.status != QuestionStatus.Rejected,
            Question.status != QuestionStatus.Archived,
        )
        if exclude_question_id is not None:
            stmt = stmt.where(Question.id != exclude_question_id)
        result = await self.session.execute(stmt)
        for question in result.scalars():
            if normalize_question_text(question.question_text) == normalized:
                return question
        return None

    async def find_semantic_duplicate(
        self,
        course_id: int,
        embedding: list[float],
        threshold: float | None = None,
        exclude_question_id: int | None = None,
    ) -> tuple[Question, float] | None:
        effective_threshold = threshold if threshold is not None else self.threshold
        dialect_name = self.session.bind.dialect.name if self.session.bind is not None else "sqlite"

        if dialect_name == "postgresql":
            cosine_distance = Question.embedding.cosine_distance(embedding)
            similarity = 1.0 - cosine_distance
            stmt = (
                select(Question, similarity.label("similarity"))
                .where(
                    Question.course_id == course_id,
                    Question.embedding.is_not(None),
                    Question.status != QuestionStatus.Rejected,
                    Question.status != QuestionStatus.Archived,
                    similarity >= effective_threshold,
                )
            )
            if exclude_question_id is not None:
                stmt = stmt.where(Question.id != exclude_question_id)
            result = await self.session.execute(stmt.order_by(cosine_distance).limit(1))
            row = result.first()
            if row is None:
                return None
            question, score = row
            return question, float(score)

        # Portable Python vector similarity for SQLite / fallback mode
        stmt = select(Question).where(
            Question.course_id == course_id,
            Question.status != QuestionStatus.Rejected,
            Question.status != QuestionStatus.Archived,
        )
        if exclude_question_id is not None:
            stmt = stmt.where(Question.id != exclude_question_id)
        result = await self.session.execute(stmt)
        best_match: Question | None = None
        best_score = -1.0
        for question in result.scalars():
            q_emb = question.embedding or compute_local_embedding(question.question_text)
            score = cosine_similarity(embedding, q_emb)
            if score >= effective_threshold and score > best_score:
                best_score = score
                best_match = question
        if best_match is None:
            return None
        return best_match, float(best_score)

    async def check_duplicate(
        self,
        course_id: int,
        question_text: str,
        embedding: list[float] | None = None,
        exclude_question_id: int | None = None,
    ) -> dict[str, object]:
        exact = await self.find_exact_duplicate(
            course_id, question_text, exclude_question_id=exclude_question_id
        )
        if exact is not None:
            return {
                "kind": "exact",
                "duplicate": True,
                "question_id": exact.id,
                "matched_text": exact.question_text,
                "score": 1.0,
            }

        effective_embedding = embedding or compute_local_embedding(question_text)
        semantic = await self.find_semantic_duplicate(
            course_id,
            effective_embedding,
            exclude_question_id=exclude_question_id,
        )
        if semantic is not None:
            question, score = semantic
            return {
                "kind": "semantic",
                "duplicate": True,
                "question_id": question.id,
                "matched_text": question.question_text,
                "score": round(score, 4),
            }

        return {
            "kind": "none",
            "duplicate": False,
            "question_id": None,
            "matched_text": None,
            "score": None,
        }
