from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr

from app.models.enums import (
    BloomLevel,
    Difficulty,
    PaperStatus,
    QuestionStatus,
    QuestionType,
    UserRole,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")


class UserCreate(ORMModel):
    name: StrictStr = Field(min_length=1, max_length=200)
    email: StrictStr = Field(min_length=3, max_length=255)
    password: StrictStr = Field(min_length=4, max_length=128)
    role: UserRole = UserRole.faculty
    department: StrictStr = "Computer Science & Engineering"


class UserLogin(ORMModel):
    email: StrictStr = Field(min_length=3)
    password: StrictStr = Field(min_length=1)


class UserResponse(ORMModel):
    id: StrictInt
    name: StrictStr
    email: StrictStr
    role: UserRole
    department: StrictStr
    is_active: StrictBool
    created_at: datetime


class UserUpdate(ORMModel):
    role: UserRole | None = None
    is_active: StrictBool | None = None
    department: StrictStr | None = None


class TokenResponse(ORMModel):
    access_token: StrictStr
    token_type: StrictStr = "bearer"
    user: UserResponse


class CourseCreate(ORMModel):
    course_code: StrictStr = Field(min_length=1, max_length=50)
    course_name: StrictStr = Field(min_length=1, max_length=255)
    programme: StrictStr = Field(min_length=1, max_length=100)
    semester: StrictInt = Field(ge=1, le=12)
    academic_year: StrictStr = Field(min_length=1, max_length=20)
    department: StrictStr = Field(min_length=1, max_length=100)
    credits: StrictInt = Field(ge=0)
    exam_type: StrictStr = Field(default="End Semester Examination", min_length=1, max_length=100)
    total_marks: StrictInt = Field(gt=0)
    duration_minutes: StrictInt = Field(gt=0)


class CourseUpdate(ORMModel):
    course_name: StrictStr | None = None
    programme: StrictStr | None = None
    semester: StrictInt | None = Field(default=None, ge=1, le=12)
    academic_year: StrictStr | None = None
    department: StrictStr | None = None
    credits: StrictInt | None = Field(default=None, ge=0)
    exam_type: StrictStr | None = None
    total_marks: StrictInt | None = Field(default=None, gt=0)
    duration_minutes: StrictInt | None = Field(default=None, gt=0)


class CourseResponse(CourseCreate):
    id: StrictInt
    created_by: StrictInt
    created_at: datetime


class CourseOutcomeCreate(ORMModel):
    co_code: StrictStr = Field(min_length=1, max_length=20)
    description: StrictStr = Field(min_length=1)


class CourseOutcomeResponse(CourseOutcomeCreate):
    id: StrictInt
    course_id: StrictInt


class UnitCreate(ORMModel):
    unit_number: StrictInt = Field(ge=1)
    unit_title: StrictStr = Field(min_length=1, max_length=255)
    topics: list[StrictStr] = Field(min_length=1)


class UnitResponse(UnitCreate):
    id: StrictInt
    course_id: StrictInt


class QuestionCreate(ORMModel):
    course_id: StrictInt
    unit_id: StrictInt
    co_id: StrictInt
    topic: StrictStr = ""
    question_text: StrictStr = Field(min_length=1)
    marks: StrictInt = Field(gt=0)
    question_type: QuestionType
    bloom_level: BloomLevel
    difficulty: Difficulty
    keywords: list[StrictStr] = Field(default_factory=list)
    options: list[StrictStr] | None = None
    source: StrictStr = "Manual"
    question_group_id: StrictStr | None = None
    embedding: list[float] | None = Field(default=None, min_length=768, max_length=768)


class QuestionUpdate(ORMModel):
    question_text: StrictStr | None = Field(default=None, min_length=1)
    topic: StrictStr | None = None
    marks: StrictInt | None = Field(default=None, gt=0)
    question_type: QuestionType | None = None
    bloom_level: BloomLevel | None = None
    difficulty: Difficulty | None = None
    co_id: StrictInt | None = None
    unit_id: StrictInt | None = None
    keywords: list[StrictStr] | None = None
    options: list[StrictStr] | None = None
    question_group_id: StrictStr | None = None
    status: QuestionStatus | None = None
    embedding: list[float] | None = None
    change_reason: StrictStr = "Faculty_Edited"


class QuestionVersionResponse(ORMModel):
    id: StrictInt
    question_id: StrictInt
    version_number: StrictInt
    question_text: StrictStr
    bloom_level: StrictStr | None = None
    marks: StrictInt | None = None
    change_reason: StrictStr
    ai_model: StrictStr | None = None
    changed_by: StrictInt
    created_at: datetime


class QuestionResponse(ORMModel):
    id: StrictInt
    course_id: StrictInt
    unit_id: StrictInt
    co_id: StrictInt
    topic: StrictStr
    question_text: StrictStr
    marks: StrictInt
    question_type: QuestionType
    bloom_level: BloomLevel
    difficulty: Difficulty
    keywords: list[StrictStr] = Field(default_factory=list)
    options: list[StrictStr] | None = None
    source: StrictStr
    question_group_id: StrictStr | None = None
    status: QuestionStatus
    validation_report: dict[str, Any] | None = None
    version: StrictInt
    created_by: StrictInt
    approved_by: StrictInt | None = None
    created_at: datetime
    updated_at: datetime


class ValidationChecks(ORMModel):
    grammar: StrictBool
    syllabus_relevance: StrictBool
    co_alignment: StrictBool
    bloom_alignment: StrictBool
    difficulty: StrictBool
    marks_suitability: StrictBool
    ambiguity: StrictBool
    completeness: StrictBool
    duplicate: StrictBool


class AIValidationOutput(ORMModel):
    valid: StrictBool
    detected_bloom: StrictStr = Field(min_length=1)
    confidence: float = 0.9
    syllabus_relevant: StrictBool
    co_aligned: StrictBool
    checks: ValidationChecks | None = None
    issues: list[StrictStr]
    recommendation: StrictStr = Field(min_length=1)
    suggested_rewrite: StrictStr | None = None
    duplicate_info: dict[str, Any] | None = None
    ai_provider: StrictStr = "local-neural-nlp"


class ValidationRequest(ORMModel):
    question_id: StrictInt
    embedding: list[float] | None = Field(default=None, min_length=768, max_length=768)


class RegenerateRequest(ORMModel):
    count: StrictInt = Field(default=3, ge=1, le=5)
    target_bloom: BloomLevel | None = None
    instruction: StrictStr | None = None


class RegeneratedCandidate(ORMModel):
    question_text: StrictStr
    bloom_level: BloomLevel
    marks: StrictInt
    validation: AIValidationOutput


class RegenerateResponse(ORMModel):
    question_id: StrictInt
    candidates: list[RegeneratedCandidate]


class AcceptCorrectionRequest(ORMModel):
    question_text: StrictStr = Field(min_length=1)
    bloom_level: BloomLevel | None = None
    change_reason: StrictStr = "AI_Suggested"


class BlueprintSection(ORMModel):
    name: StrictStr = Field(min_length=1)
    question_count: StrictInt = Field(gt=0)
    marks_per_question: StrictInt = Field(gt=0)
    optional_questions: StrictInt = Field(default=0, ge=0)
    allowed_bloom_levels: list[BloomLevel] = Field(default_factory=list)
    co_distribution: dict[StrictStr, StrictInt] = Field(default_factory=dict)
    unit_distribution: dict[StrictStr, StrictInt] = Field(default_factory=dict)
    question_types: list[QuestionType] = Field(default_factory=list)
    difficulty: Difficulty | None = None


class BlueprintStructure(ORMModel):
    sections: list[BlueprintSection] = Field(min_length=1)


class BlueprintCreate(ORMModel):
    course_id: StrictInt
    title: StrictStr = Field(min_length=1, max_length=255)
    exam_type: StrictStr = Field(min_length=1, max_length=100)
    total_marks: StrictInt = Field(gt=0)
    duration_minutes: StrictInt = Field(gt=0)
    structure: BlueprintStructure


class BlueprintResponse(ORMModel):
    id: StrictInt
    course_id: StrictInt
    title: StrictStr
    exam_type: StrictStr
    total_marks: StrictInt
    duration_minutes: StrictInt
    structure: BlueprintStructure


class TemplateCreate(ORMModel):
    name: StrictStr = Field(min_length=1, max_length=200)
    university_name: StrictStr = Field(min_length=1, max_length=255)
    university_subtitle: StrictStr = ""
    exam_name: StrictStr = "END SEMESTER EXAMINATION"
    header_text: StrictStr = ""
    footer_text: StrictStr = "Confidential — University Examination Cell"
    instructions: list[StrictStr] = Field(default_factory=list)
    show_page_numbers: StrictBool = True
    show_co_bloom: StrictBool = True
    is_default: StrictBool = False


class TemplateResponse(TemplateCreate):
    id: StrictInt
    logo_path: StrictStr | None = None
    docx_template_path: StrictStr | None = None
    created_by: StrictInt
    created_at: datetime


class PaperCreate(ORMModel):
    title: StrictStr | None = None
    course_id: StrictInt
    blueprint_id: StrictInt
    template_id: StrictInt | None = None
    academic_year: StrictStr = Field(min_length=1, max_length=20)
    allow_ai_gap_fill: StrictBool = False


class PaperQuestionDetail(ORMModel):
    id: StrictInt
    paper_id: StrictInt
    question_id: StrictInt
    section_name: StrictStr
    question_order: StrictInt
    marks: StrictInt
    is_optional: StrictBool = False
    custom_label: StrictStr | None = None
    question: QuestionResponse


class PaperResponse(ORMModel):
    id: StrictInt
    title: StrictStr
    course_id: StrictInt
    blueprint_id: StrictInt
    template_id: StrictInt | None = None
    academic_year: StrictStr
    status: PaperStatus
    version: StrictInt
    validation_summary: dict[str, Any] | None = None
    docx_path: StrictStr | None = None
    pdf_path: StrictStr | None = None
    document_hash: StrictStr | None = None
    created_by: StrictInt
    approved_by: StrictInt | None = None
    created_at: datetime
    updated_at: datetime


class PaperDetailResponse(PaperResponse):
    items: list[PaperQuestionDetail] = Field(default_factory=list)


class PaperQuestionReplace(ORMModel):
    new_question_id: StrictInt


class PaperQuestionReorder(ORMModel):
    ordered_paper_question_ids: list[StrictInt] = Field(min_length=1)


class PaperQuestionInlineEdit(ORMModel):
    question_text: StrictStr | None = Field(default=None, min_length=1)
    marks: StrictInt | None = Field(default=None, gt=0)
    bloom_level: BloomLevel | None = None


class AuditLogResponse(ORMModel):
    id: StrictInt
    entity_type: StrictStr
    entity_id: StrictInt
    action: StrictStr
    performed_by: StrictInt
    performer_name: StrictStr | None = None
    metadata_json: dict[str, Any] | None = None
    timestamp: datetime


class AISettingsPayload(ORMModel):
    ai_provider_mode: StrictStr = "auto"
    duplicate_similarity_threshold: float = Field(default=0.85, ge=0.5, le=0.99)
    openai_model: StrictStr = "gpt-4o-mini"
    gemini_model: StrictStr = "gemini-2.0-flash"
    openai_api_key: StrictStr | None = None
    gemini_api_key: StrictStr | None = None
