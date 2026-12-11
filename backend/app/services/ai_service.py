from abc import ABC, abstractmethod
import json
import logging
import re
from typing import Any

import httpx

from app.core.config import get_settings
from app.models.enums import BloomLevel
from app.schemas.schemas import AIValidationOutput, ValidationChecks
from app.services.embedding_service import canonicalize_tokens, cosine_similarity, compute_local_embedding

logger = logging.getLogger(__name__)

BLOOM_ORDER = [
    BloomLevel.Remember,
    BloomLevel.Understand,
    BloomLevel.Apply,
    BloomLevel.Analyze,
    BloomLevel.Evaluate,
    BloomLevel.Create,
]

# Weighted cognitive phrase & verb patterns (context-aware beyond single-word lookup)
BLOOM_PATTERNS: dict[BloomLevel, list[tuple[str, float]]] = {
    BloomLevel.Create: [
        (r"\bdesign\b.*\b(schema|architecture|system|network|algorithm|model|solution|framework)\b", 3.5),
        (r"\b(formulate|architect|construct|devise|propose|invent|develop|synthesize)\b", 2.6),
        (r"\bbuild\b.*\b(new|custom|complete)\b", 2.4),
        (r"\bdesign\b", 2.0),
    ],
    BloomLevel.Evaluate: [
        (r"\b(evaluate|critique|justify|assess|appraise|defend|judge|recommend)\b", 2.6),
        (r"\bwhich\s+(is|approach|algorithm|method)\s+better\b", 2.5),
        (r"\bcritically\s+(analyze|examine|review)\b", 2.5),
    ],
    BloomLevel.Analyze: [
        (r"\b(analyze|analyse|differentiate|distinguish|compare|contrast|examine|investigate)\b", 2.5),
        (r"\b(time|space)\s+complexity\b", 2.4),
        (r"\btrace\b.*\b(execution|algorithm|steps|tree|graph)\b", 2.4),
        (r"\bwhy\s+does\b", 1.8),
    ],
    BloomLevel.Apply: [
        (r"\b(calculate|compute|solve|implement|demonstrate|apply|execute|convert|simulate|use)\b", 2.4),
        (r"\bfind\s+the\s+(shortest|optimal|value|output|result)\b", 2.3),
        (r"\bwrite\s+(a\s+)?(program|code|sql|query|function|algorithm)\b", 2.2),
    ],
    BloomLevel.Understand: [
        (r"\b(explain|describe|summarize|classify|interpret|discuss|illustrate|paraphrase)\b", 2.3),
        (r"\bworking\s+principle\b", 2.2),
        (r"\bwhat\s+do\s+you\s+mean\s+by\b", 2.0),
    ],
    BloomLevel.Remember: [
        (r"\b(define|list|state|name|identify|recall|mention|enumerate|who|when)\b", 2.4),
        (r"\bwhat\s+is\s+(a|an|the)?\s*[a-z0-9\s]{2,30}\??$", 2.0),
    ],
}

OFF_TOPIC_PENALTIES = {
    "photovoltaic", "solar", "thermodynamics", "anatomy", "photosynthesis",
    "metallurgy", "concrete", "poetry", "shakespeare", "botany", "geology",
}


class AIProvider(ABC):
    """Provider boundary for structured AI operations."""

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
    """Base provider with a shared strict JSON parser."""

    @staticmethod
    def parse_validation_output(payload: dict[str, Any]) -> AIValidationOutput:
        return AIValidationOutput.model_validate(payload)


class LocalNLPProvider(StructuredAIProvider):
    """Explainable hybrid NLP + rule-based validation & regeneration engine."""

    provider_name = "local-neural-nlp"

    def _detect_bloom(self, text: str) -> tuple[BloomLevel, float]:
        lowered = text.lower().strip()
        scores: dict[BloomLevel, float] = {lvl: 0.0 for lvl in BLOOM_ORDER}
        for level, patterns in BLOOM_PATTERNS.items():
            for pattern, weight in patterns:
                if re.search(pattern, lowered):
                    scores[level] += weight

        best_level = max(BLOOM_ORDER, key=lambda lvl: (scores[lvl], BLOOM_ORDER.index(lvl)))
        best_score = scores[best_level]
        if best_score == 0.0:
            # Fallback heuristic based on question length and structure
            words = lowered.split()
            if len(words) <= 7:
                return BloomLevel.Remember, 0.62
            return BloomLevel.Understand, 0.65
        total = sum(scores.values()) or 1.0
        confidence = round(min(0.97, max(0.68, 0.55 + (best_score / total) * 0.42)), 2)
        return best_level, confidence

    def _check_syllabus_relevance(self, text: str, course_context: dict[str, Any]) -> tuple[bool, str | None]:
        unit_title = str(course_context.get("unit_title", ""))
        topics = course_context.get("topics") or []
        course_name = str(course_context.get("course_name", ""))
        topic = str(course_context.get("topic", ""))

        q_tokens = set(canonicalize_tokens(text))
        if q_tokens & OFF_TOPIC_PENALTIES:
            syllabus_tokens = set(canonicalize_tokens(f"{course_name} {unit_title} {' '.join(topics)}"))
            if not (q_tokens & OFF_TOPIC_PENALTIES & syllabus_tokens):
                return (
                    False,
                    f"Question appears unrelated to unit '{unit_title}' and prescribed syllabus topics.",
                )

        syllabus_corpus = f"{course_name} {unit_title} {topic} {' '.join(topics)}"
        s_tokens = set(canonicalize_tokens(syllabus_corpus))
        overlap = q_tokens & s_tokens
        vec_sim = cosine_similarity(
            compute_local_embedding(text),
            compute_local_embedding(syllabus_corpus),
        )
        if not overlap and vec_sim < 0.16:
            return (
                False,
                f"Low semantic alignment with unit '{unit_title}' ({', '.join(topics[:3]) or 'no topics'}).",
            )
        return True, None

    def _check_co_alignment(
        self,
        text: str,
        detected_bloom: BloomLevel,
        co_description: str,
        declared_co_code: str,
    ) -> tuple[bool, str | None]:
        if not co_description.strip():
            return True, None
        co_detected, _ = self._detect_bloom(co_description)
        q_idx = BLOOM_ORDER.index(detected_bloom)
        co_idx = BLOOM_ORDER.index(co_detected)

        q_tokens = set(canonicalize_tokens(text))
        co_tokens = set(canonicalize_tokens(co_description))
        vec_sim = cosine_similarity(
            compute_local_embedding(text),
            compute_local_embedding(co_description),
        )
        # Allow +-2 cognitive band unless completely mismatched or off-domain
        if q_tokens & OFF_TOPIC_PENALTIES and not (q_tokens & co_tokens):
            return False, f"Question content does not align with {declared_co_code} ({co_description})."
        if abs(q_idx - co_idx) >= 3 and vec_sim < 0.12:
            return (
                False,
                f"{declared_co_code} targets '{co_detected.value}' level, whereas question reflects '{detected_bloom.value}'.",
            )
        return True, None

    def _check_grammar_and_clarity(self, text: str) -> tuple[bool, bool, bool, list[str]]:
        issues: list[str] = []
        grammar_ok = True
        ambiguity_ok = True
        completeness_ok = True

        stripped = text.strip()
        words = stripped.split()
        if len(words) < 4:
            completeness_ok = False
            issues.append("Question is incomplete or too brief to define a clear academic task.")
        if stripped and not stripped[0].isupper():
            grammar_ok = False
            issues.append("Question should start with a capitalized word.")
        if stripped and stripped[-1] not in {".", "?"}:
            grammar_ok = False
            issues.append("Question lacks proper ending punctuation ('.' or '?').")
        if "  " in stripped:
            grammar_ok = False
            issues.append("Contains irregular spacing or formatting issues.")

        vague_phrases = [
            r"\bexplain it\b",
            r"\bwrite about\b",
            r"\bdescribe something\b",
            r"\betc\.?\b",
            r"\banything\b",
            r"\bshort note on this\b",
        ]
        for pat in vague_phrases:
            if re.search(pat, stripped.lower()):
                ambiguity_ok = False
                issues.append("Question phrasing is vague or ambiguous; specify exact scope and expected task.")
                break

        if len(words) >= 4 and not re.search(
            r"\b(define|list|state|name|explain|describe|summarize|calculate|compute|solve|implement|demonstrate|apply|analyze|analyse|compare|differentiate|evaluate|justify|critique|design|formulate|develop|construct|write|what|how|why|find|trace|illustrate|discuss)\b",
            stripped.lower(),
        ):
            ambiguity_ok = False
            issues.append("Expected cognitive action verb/task is not clearly defined.")

        return grammar_ok, ambiguity_ok, completeness_ok, issues

    async def validate_question(
        self,
        question_text: str,
        course_context: dict[str, Any],
        co_description: str,
    ) -> AIValidationOutput:
        declared_bloom_raw = str(course_context.get("declared_bloom", "Understand"))
        try:
            declared_bloom = BloomLevel(declared_bloom_raw)
        except ValueError:
            declared_bloom = BloomLevel.Understand

        marks = int(course_context.get("marks", 5))
        difficulty = str(course_context.get("difficulty", "Medium"))
        declared_co_code = str(course_context.get("co_code", "CO1"))

        detected_bloom, confidence = self._detect_bloom(question_text)
        bloom_ok = detected_bloom == declared_bloom
        issues: list[str] = []

        if not bloom_ok:
            issues.append(
                f"Declared Bloom level '{declared_bloom.value}' does not match detected cognitive requirement '{detected_bloom.value}'."
            )

        syllabus_ok, syllabus_issue = self._check_syllabus_relevance(question_text, course_context)
        if not syllabus_ok and syllabus_issue:
            issues.append(syllabus_issue)

        co_ok, co_issue = self._check_co_alignment(
            question_text, detected_bloom, co_description, declared_co_code
        )
        if not co_ok and co_issue:
            issues.append(co_issue)

        grammar_ok, ambiguity_ok, completeness_ok, quality_issues = self._check_grammar_and_clarity(
            question_text
        )
        issues.extend(quality_issues)

        # Marks & Difficulty consistency
        marks_ok = True
        difficulty_ok = True
        detected_idx = BLOOM_ORDER.index(detected_bloom)
        if marks <= 2 and detected_idx >= 4:
            marks_ok = False
            issues.append(
                f"High cognitive task ({detected_bloom.value}) is unsuitable for {marks} mark(s); increase marks or simplify task."
            )
        elif marks >= 8 and detected_idx == 0 and len(question_text.split()) < 10:
            marks_ok = False
            issues.append(
                f"Simple recall question is insufficient for {marks} marks; add analytical or application depth."
            )

        if difficulty == "Hard" and detected_idx <= 1 and marks <= 2:
            difficulty_ok = False
            issues.append("Declared difficulty 'Hard' is inconsistent with low-cognitive, low-mark recall question.")
        elif difficulty == "Easy" and detected_idx >= 4 and marks >= 8:
            difficulty_ok = False
            issues.append("Declared difficulty 'Easy' is inconsistent with high-cognitive synthesis/evaluation task.")

        valid = all([
            bloom_ok,
            syllabus_ok,
            co_ok,
            grammar_ok,
            ambiguity_ok,
            completeness_ok,
            marks_ok,
            difficulty_ok,
        ])

        suggested_rewrite = self._build_rewrite(
            question_text,
            declared_bloom,
            course_context,
            valid,
        )
        if valid:
            recommendation = (
                f"Question meets academic standards for {declared_co_code}, "
                f"Bloom level '{declared_bloom.value}', and syllabus alignment."
            )
        elif not syllabus_ok:
            unit_title = course_context.get("unit_title", "the selected unit")
            topics = course_context.get("topics") or []
            topic_hint = topics[0] if topics else unit_title
            recommendation = f"Replace or rewrite the question to directly assess '{topic_hint}' from {unit_title}."
        elif not bloom_ok:
            recommendation = (
                f"Either update declared Bloom level to '{detected_bloom.value}' "
                f"or rewrite the question using '{declared_bloom.value}' cognitive verbs."
            )
        else:
            recommendation = "Refine phrasing using the suggested rewrite to resolve clarity, marks, or grammar issues."

        return AIValidationOutput(
            valid=valid,
            detected_bloom=detected_bloom.value,
            confidence=confidence,
            syllabus_relevant=syllabus_ok,
            co_aligned=co_ok,
            checks=ValidationChecks(
                grammar=grammar_ok,
                syllabus_relevance=syllabus_ok,
                co_alignment=co_ok,
                bloom_alignment=bloom_ok,
                difficulty=difficulty_ok,
                marks_suitability=marks_ok,
                ambiguity=ambiguity_ok,
                completeness=completeness_ok,
                duplicate=True,
            ),
            issues=issues,
            recommendation=recommendation,
            suggested_rewrite=None if valid else suggested_rewrite,
            ai_provider=self.provider_name,
        )

    def _build_rewrite(
        self,
        question_text: str,
        target_bloom: BloomLevel,
        course_context: dict[str, Any],
        is_valid: bool,
    ) -> str:
        if is_valid:
            return question_text
        unit_title = str(course_context.get("unit_title", "the prescribed unit"))
        topics = course_context.get("topics") or []
        focus_topic = str(course_context.get("topic") or (topics[0] if topics else unit_title))
        marks = int(course_context.get("marks", 5))

        cleaned = question_text.strip()
        # If off-topic, generate a syllabus-grounded rewrite
        q_tokens = set(canonicalize_tokens(cleaned))
        if q_tokens & OFF_TOPIC_PENALTIES:
            return self._template_for_bloom(target_bloom, focus_topic, unit_title, marks, variant=0)

        # Otherwise adapt phrasing to target Bloom level & fix punctuation
        core = re.sub(
            r"^(define|list|state|explain|describe|calculate|solve|implement|analyze|analyse|compare|evaluate|justify|design|formulate|write about)\s+",
            "",
            cleaned.rstrip(".?"),
            flags=re.IGNORECASE,
        ).strip()
        if not core or len(core.split()) < 2:
            return self._template_for_bloom(target_bloom, focus_topic, unit_title, marks, variant=0)

        starters = {
            BloomLevel.Remember: f"Define and list the key characteristics of {core}.",
            BloomLevel.Understand: f"Explain the working principles and significance of {core}.",
            BloomLevel.Apply: f"Demonstrate how {core} can be applied to solve a practical problem with suitable steps.",
            BloomLevel.Analyze: f"Analyze {core} by examining its key components, trade-offs, and performance characteristics.",
            BloomLevel.Evaluate: f"Evaluate the effectiveness and limitations of {core} with proper justification.",
            BloomLevel.Create: f"Design a structured architecture or algorithmic solution based on {core} satisfying practical constraints.",
        }
        return starters[target_bloom]

    def _template_for_bloom(
        self,
        bloom: BloomLevel,
        topic: str,
        unit_title: str,
        marks: int,
        variant: int = 0,
    ) -> str:
        bank: dict[BloomLevel, list[str]] = {
            BloomLevel.Remember: [
                f"Define {topic} and list its primary components in the context of {unit_title}.",
                f"State the formal definition and key properties of {topic}.",
                f"Identify the essential terminology and foundational concepts of {topic}.",
            ],
            BloomLevel.Understand: [
                f"Explain the working mechanism of {topic} with a clear illustrative example.",
                f"Describe the core principles behind {topic} and discuss its role in {unit_title}.",
                f"Summarize how {topic} operates and explain its primary advantages and constraints.",
            ],
            BloomLevel.Apply: [
                f"Demonstrate the step-by-step application of {topic} on a suitable problem instance.",
                f"Apply {topic} to construct a working solution for a realistic scenario in {unit_title}.",
                f"Solve a representative problem using {topic}, clearly showing all intermediate steps.",
            ],
            BloomLevel.Analyze: [
                f"Analyze the performance, complexity, and structural trade-offs of {topic} compared to alternative approaches.",
                f"Differentiate between key strategies in {topic} and examine scenarios where each excels.",
                f"Examine how variations in parameters affect the behavior and efficiency of {topic}.",
            ],
            BloomLevel.Evaluate: [
                f"Evaluate the strengths, limitations, and suitability of {topic} for real-world {unit_title} systems.",
                f"Critically assess when {topic} should be preferred over competing techniques, justifying your reasoning.",
                f"Justify the selection of {topic} for high-scale applications by evaluating accuracy and resource trade-offs.",
            ],
            BloomLevel.Create: [
                f"Design an end-to-end solution or architecture utilizing {topic} to address a practical {unit_title} challenge.",
                f"Formulate an optimized workflow integrating {topic} and specify its design constraints.",
                f"Construct a comprehensive model based on {topic} for a real-world problem and justify your design choices.",
            ],
        }
        options = bank[bloom]
        text = options[variant % len(options)]
        if marks >= 8 and "Justify" not in text and "detailed" not in text.lower():
            text = text.rstrip(".") + " with detailed technical justification."
        return text

    async def generate_alternatives(
        self,
        question_text: str,
        count: int,
        constraints: dict[str, Any],
    ) -> list[str]:
        bloom_raw = str(constraints.get("bloom_level", "Understand"))
        try:
            bloom = BloomLevel(bloom_raw)
        except ValueError:
            bloom = BloomLevel.Understand

        unit_title = str(constraints.get("unit_title", "Core Concepts"))
        topics = constraints.get("topics") or []
        topic = str(constraints.get("topic") or (topics[0] if topics else unit_title))
        marks = int(constraints.get("marks", 5))

        results: list[str] = []
        for idx in range(count):
            chosen_topic = topics[idx % len(topics)] if topics else topic
            results.append(self._template_for_bloom(bloom, str(chosen_topic), unit_title, marks, variant=idx))
        return results

    async def verify_semantic_duplicate(
        self,
        candidate_text: str,
        existing_text: str,
    ) -> bool:
        sim = cosine_similarity(
            compute_local_embedding(candidate_text),
            compute_local_embedding(existing_text),
        )
        return sim >= 0.80


class OpenAIProvider(LocalNLPProvider):
    """OpenAI structured JSON provider with automatic local fallback."""

    provider_name = "openai"

    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        self.api_key = api_key
        self.model = model

    async def validate_question(
        self,
        question_text: str,
        course_context: dict[str, Any],
        co_description: str,
    ) -> AIValidationOutput:
        prompt = (
            "You are a university examination quality auditor. Evaluate this question strictly and return JSON matching:\n"
            '{"valid": bool, "detected_bloom": "Remember|Understand|Apply|Analyze|Evaluate|Create", '
            '"confidence": float, "syllabus_relevant": bool, "co_aligned": bool, '
            '"issues": [str], "recommendation": str, "suggested_rewrite": str|null}\n\n'
            f"Course: {course_context.get('course_name')} | Unit: {course_context.get('unit_title')} | "
            f"Topics: {course_context.get('topics')}\n"
            f"Declared CO ({course_context.get('co_code')}): {co_description}\n"
            f"Declared Bloom: {course_context.get('declared_bloom')} | Marks: {course_context.get('marks')} | "
            f"Difficulty: {course_context.get('difficulty')}\n"
            f"Question: {question_text}"
        )
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": self.model,
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2,
                    },
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                local_base = await super().validate_question(question_text, course_context, co_description)
                return AIValidationOutput(
                    valid=bool(parsed.get("valid", local_base.valid)),
                    detected_bloom=str(parsed.get("detected_bloom", local_base.detected_bloom)),
                    confidence=float(parsed.get("confidence", 0.92)),
                    syllabus_relevant=bool(parsed.get("syllabus_relevant", local_base.syllabus_relevant)),
                    co_aligned=bool(parsed.get("co_aligned", local_base.co_aligned)),
                    checks=local_base.checks,
                    issues=[str(i) for i in parsed.get("issues", [])],
                    recommendation=str(parsed.get("recommendation", local_base.recommendation)),
                    suggested_rewrite=parsed.get("suggested_rewrite"),
                    ai_provider=f"openai:{self.model}",
                )
        except Exception as exc:
            logger.warning("OpenAI validation fallback to local NLP (%s)", exc)
            return await super().validate_question(question_text, course_context, co_description)

    async def generate_alternatives(
        self,
        question_text: str,
        count: int,
        constraints: dict[str, Any],
    ) -> list[str]:
        prompt = (
            f"Generate {count} distinct university exam question alternatives as JSON {{\"questions\": [str]}}.\n"
            f"Unit: {constraints.get('unit_title')} | Topics: {constraints.get('topics')} | "
            f"Bloom Level: {constraints.get('bloom_level')} | Marks: {constraints.get('marks')}\n"
            f"Original question: {question_text}"
        )
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": self.model,
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.5,
                    },
                )
                resp.raise_for_status()
                data = json.loads(resp.json()["choices"][0]["message"]["content"])
                questions = [str(q).strip() for q in data.get("questions", []) if str(q).strip()]
                if questions:
                    return questions[:count]
        except Exception as exc:
            logger.warning("OpenAI regeneration fallback to local NLP (%s)", exc)
        return await super().generate_alternatives(question_text, count, constraints)


class GeminiProvider(LocalNLPProvider):
    """Gemini structured JSON provider with automatic local fallback."""

    provider_name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-2.0-flash"):
        self.api_key = api_key
        self.model = model

    async def validate_question(
        self,
        question_text: str,
        course_context: dict[str, Any],
        co_description: str,
    ) -> AIValidationOutput:
        prompt = (
            "Evaluate this university exam question strictly and return JSON with keys: "
            "valid (bool), detected_bloom (Remember|Understand|Apply|Analyze|Evaluate|Create), "
            "confidence (float), syllabus_relevant (bool), co_aligned (bool), issues (list[str]), "
            "recommendation (str), suggested_rewrite (str|null).\n"
            f"Course: {course_context.get('course_name')} | Unit: {course_context.get('unit_title')} | "
            f"Topics: {course_context.get('topics')}\n"
            f"CO ({course_context.get('co_code')}): {co_description}\n"
            f"Declared Bloom: {course_context.get('declared_bloom')} | Marks: {course_context.get('marks')}\n"
            f"Question: {question_text}"
        )
        try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.model}:generateContent?key={self.api_key}"
            )
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                )
                resp.raise_for_status()
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(text)
                local_base = await super().validate_question(question_text, course_context, co_description)
                return AIValidationOutput(
                    valid=bool(parsed.get("valid", local_base.valid)),
                    detected_bloom=str(parsed.get("detected_bloom", local_base.detected_bloom)),
                    confidence=float(parsed.get("confidence", 0.92)),
                    syllabus_relevant=bool(parsed.get("syllabus_relevant", local_base.syllabus_relevant)),
                    co_aligned=bool(parsed.get("co_aligned", local_base.co_aligned)),
                    checks=local_base.checks,
                    issues=[str(i) for i in parsed.get("issues", [])],
                    recommendation=str(parsed.get("recommendation", local_base.recommendation)),
                    suggested_rewrite=parsed.get("suggested_rewrite"),
                    ai_provider=f"gemini:{self.model}",
                )
        except Exception as exc:
            logger.warning("Gemini validation fallback to local NLP (%s)", exc)
            return await super().validate_question(question_text, course_context, co_description)


def get_ai_provider(config_override: dict[str, Any] | None = None) -> AIProvider:
    settings = get_settings()
    cfg = config_override or {}
    mode = str(cfg.get("ai_provider_mode") or settings.ai_provider_mode).lower()
    openai_key = cfg.get("openai_api_key") or settings.openai_api_key
    gemini_key = cfg.get("gemini_api_key") or settings.gemini_api_key
    openai_model = str(cfg.get("openai_model") or settings.openai_model)
    gemini_model = str(cfg.get("gemini_model") or settings.gemini_model)

    if mode == "openai" and openai_key:
        return OpenAIProvider(openai_key, openai_model)
    if mode == "gemini" and gemini_key:
        return GeminiProvider(gemini_key, gemini_model)
    if mode == "auto":
        if gemini_key:
            return GeminiProvider(gemini_key, gemini_model)
        if openai_key:
            return OpenAIProvider(openai_key, openai_model)
    return LocalNLPProvider()
