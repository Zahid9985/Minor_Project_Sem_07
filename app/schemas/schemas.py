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


class CourseCreate(ORMModel):
    course_code: StrictStr = Field(min_length=1, max_length=50)
    course_name: StrictStr = Field(min_length=1, max_length=255)
    programme: StrictStr = Field(min_length=1, max_length=100)
    semester: StrictInt = Field(ge=1, le=12)
    academic_year: StrictStr = Field(min_length=1, max_length=20)
    department: StrictStr = Field(min_length=1, max_length=100)
    credits: StrictInt = Field(ge=0)
    total_marks: StrictInt = Field(gt=0)
    duration_minutes: StrictInt = Field(gt=0)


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
    question_text: StrictStr = Field(min_length=1)
    marks: StrictInt = Field(gt=0)
    question_type: QuestionType
    bloom_level: BloomLevel
    difficulty: Difficulty
    embedding: list[float] | None = Field(default=None, min_length=768, max_length=768)


class QuestionUpdate(ORMModel):
    question_text: StrictStr | None = Field(default=None, min_length=1)
    marks: StrictInt | None = Field(default=None, gt=0)
    question_type: QuestionType | None = None
    bloom_level: BloomLevel | None = None
    difficulty: Difficulty | None = None
    co_id: StrictInt | None = None
    unit_id: StrictInt | None = None
    embedding: list[float] | None = None
    change_reason: StrictStr = "Faculty_Edited"


class QuestionResponse(ORMModel):
    id: StrictInt
    course_id: StrictInt
    unit_id: StrictInt
    co_id: StrictInt
    question_text: StrictStr
    marks: StrictInt
    question_type: QuestionType
    bloom_level: BloomLevel
    difficulty: Difficulty
    status: QuestionStatus
    validation_report: dict[str, Any] | None = None
    version: StrictInt
    created_by: StrictInt
    approved_by: StrictInt | None = None
    created_at: datetime
    updated_at: datetime


class AIValidationOutput(ORMModel):
    valid: StrictBool
    detected_bloom: StrictStr = Field(min_length=1)
    syllabus_relevant: StrictBool
    co_aligned: StrictBool
    issues: list[StrictStr]
    recommendation: StrictStr = Field(min_length=1)
    suggested_rewrite: StrictStr | None = None


class ValidationRequest(ORMModel):
    question_id: StrictInt
    embedding: list[float] | None = Field(default=None, min_length=768, max_length=768)


class BlueprintSection(ORMModel):
    name: StrictStr = Field(min_length=1)
    question_count: StrictInt = Field(gt=0)
    marks_per_question: StrictInt = Field(gt=0)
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


class PaperCreate(ORMModel):
    course_id: StrictInt
    blueprint_id: StrictInt
    academic_year: StrictStr = Field(min_length=1, max_length=20)


class PaperQuestionResponse(ORMModel):
    id: StrictInt
    paper_id: StrictInt
    question_id: StrictInt
    section_name: StrictStr
    question_order: StrictInt
    marks: StrictInt


class PaperResponse(ORMModel):
    id: StrictInt
    course_id: StrictInt
    blueprint_id: StrictInt
    academic_year: StrictStr
    status: PaperStatus
    validation_summary: dict[str, Any] | None = None
    docx_path: StrictStr | None = None
    pdf_path: StrictStr | None = None
    created_by: StrictInt
    approved_by: StrictInt | None = None
    created_at: datetime
