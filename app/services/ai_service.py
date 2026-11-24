from abc import ABC, abstractmethod
from typing import Any

from app.schemas.schemas import AIValidationOutput


class AIProvider(ABC):
    """Provider boundary for structured AI operations.

    Implementations must validate provider JSON against Pydantic and must never
    make the deterministic duplicate, marks, or blueprint logic depend on an
    external model response.
    """

    @abstractmethod
    async def validate_question(
        self,
        question_text: str,
        course_context: dict[str, Any],
        co_description: str,
    ) -> AIValidationOutput:
        raise NotImplementedError

    @abstractmethod
    async def generate_alternatives(
        self,
        question_text: str,
        count: int,
        constraints: dict[str, Any],
    ) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    async def verify_semantic_duplicate(
        self,
        candidate_text: str,
        existing_text: str,
    ) -> bool:
        raise NotImplementedError


class StructuredAIProvider(AIProvider):
    """Base provider with a shared strict JSON parser.

    Concrete API integrations should implement transport in the abstract methods
    and can call parse_validation_output for response validation.
    """

    @staticmethod
    def parse_validation_output(payload: dict[str, Any]) -> AIValidationOutput:
        return AIValidationOutput.model_validate(payload)

    async def validate_question(
        self,
        question_text: str,
        course_context: dict[str, Any],
        co_description: str,
    ) -> AIValidationOutput:
        raise NotImplementedError("Configure a concrete AI provider.")

    async def generate_alternatives(
        self,
        question_text: str,
        count: int,
        constraints: dict[str, Any],
    ) -> list[str]:
        raise NotImplementedError("Configure a concrete AI provider.")

    async def verify_semantic_duplicate(
        self,
        candidate_text: str,
        existing_text: str,
    ) -> bool:
        raise NotImplementedError("Configure a concrete AI provider.")
