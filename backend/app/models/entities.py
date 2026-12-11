from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import (
    BloomLevel,
    Difficulty,
    PaperStatus,
    QuestionStatus,
    QuestionType,
    UserRole,
)
from app.models.types import JSONType, VectorType


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), nullable=False
    )


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", create_constraint=True, validate_strings=True),
        nullable=False,
    )
    department: Mapped[str] = mapped_column(String(120), nullable=False, default="Computer Science")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    courses: Mapped[list["Course"]] = relationship(back_populates="creator")


class Course(Base, TimestampMixin):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    course_name: Mapped[str] = mapped_column(String(255), nullable=False)
    programme: Mapped[str] = mapped_column(String(100), nullable=False)
    semester: Mapped[int] = mapped_column(Integer, nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False)
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    exam_type: Mapped[str] = mapped_column(
        String(100), nullable=False, default="End Semester Examination"
    )
    total_marks: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    creator: Mapped["User"] = relationship(back_populates="courses")
    outcomes: Mapped[list["CourseOutcome"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    units: Mapped[list["Unit"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    questions: Mapped[list["Question"]] = relationship(back_populates="course")
    blueprints: Mapped[list["PaperBlueprint"]] = relationship(back_populates="course")


class CourseOutcome(Base):
    __tablename__ = "course_outcomes"
    __table_args__ = (UniqueConstraint("course_id", "co_code", name="uq_course_co_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    co_code: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    course: Mapped["Course"] = relationship(back_populates="outcomes")
    questions: Mapped[list["Question"]] = relationship(back_populates="course_outcome")


class Unit(Base):
    __tablename__ = "units"
    __table_args__ = (UniqueConstraint("course_id", "unit_number", name="uq_course_unit"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    unit_number: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_title: Mapped[str] = mapped_column(String(255), nullable=False)
    topics: Mapped[list[str]] = mapped_column(JSONType(), nullable=False, default=list)

    course: Mapped["Course"] = relationship(back_populates="units")
    questions: Mapped[list["Question"]] = relationship(back_populates="unit")


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id", ondelete="RESTRICT"))
    co_id: Mapped[int] = mapped_column(
        ForeignKey("course_outcomes.id", ondelete="RESTRICT")
    )
    topic: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    marks: Mapped[int] = mapped_column(Integer, nullable=False)
    question_type: Mapped[QuestionType] = mapped_column(
        Enum(QuestionType, name="question_type", create_constraint=True, validate_strings=True),
        nullable=False,
    )
    bloom_level: Mapped[BloomLevel] = mapped_column(
        Enum(BloomLevel, name="bloom_level", create_constraint=True, validate_strings=True),
        nullable=False,
    )
    difficulty: Mapped[Difficulty] = mapped_column(
        Enum(Difficulty, name="difficulty", create_constraint=True, validate_strings=True),
        nullable=False,
    )
    keywords: Mapped[list[str]] = mapped_column(JSONType(), nullable=False, default=list)
    options: Mapped[list[str] | None] = mapped_column(JSONType(), nullable=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False, default="Manual")
    question_group_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[QuestionStatus] = mapped_column(
        Enum(
            QuestionStatus,
            name="question_status",
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
        default=QuestionStatus.Draft,
    )
    validation_report: Mapped[dict[str, Any] | None] = mapped_column(
        JSONType(), nullable=True
    )
    embedding: Mapped[list[float] | None] = mapped_column(VectorType(768), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), nullable=False
    )

    course: Mapped["Course"] = relationship(back_populates="questions")
    unit: Mapped["Unit"] = relationship(back_populates="questions")
    course_outcome: Mapped["CourseOutcome"] = relationship(back_populates="questions")
    creator: Mapped["User"] = relationship(foreign_keys=[created_by])
    approver: Mapped["User | None"] = relationship(foreign_keys=[approved_by])
    versions: Mapped[list["QuestionVersion"]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )
    paper_links: Mapped[list["PaperQuestion"]] = relationship(back_populates="question")


class QuestionVersion(Base):
    __tablename__ = "question_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    bloom_level: Mapped[str | None] = mapped_column(String(50), nullable=True)
    marks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    change_reason: Mapped[str] = mapped_column(String(120), nullable=False)
    ai_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    changed_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)

    question: Mapped["Question"] = relationship(back_populates="versions")
    changer: Mapped["User"] = relationship()


class PaperBlueprint(Base):
    __tablename__ = "paper_blueprints"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    exam_type: Mapped[str] = mapped_column(String(100), nullable=False)
    total_marks: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    structure: Mapped[dict[str, Any]] = mapped_column(JSONType(), nullable=False)

    course: Mapped["Course"] = relationship(back_populates="blueprints")
    papers: Mapped[list["QuestionPaper"]] = relationship(back_populates="blueprint")


class PaperTemplate(Base, TimestampMixin):
    __tablename__ = "paper_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    university_name: Mapped[str] = mapped_column(String(255), nullable=False)
    university_subtitle: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    exam_name: Mapped[str] = mapped_column(String(255), nullable=False, default="END SEMESTER EXAMINATION")
    header_text: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    footer_text: Mapped[str] = mapped_column(
        String(255), nullable=False, default="Confidential — University Examination Cell"
    )
    logo_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    docx_template_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    instructions: Mapped[list[str]] = mapped_column(JSONType(), nullable=False, default=list)
    show_page_numbers: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    show_co_bloom: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    creator: Mapped["User"] = relationship()


class QuestionPaper(Base, TimestampMixin):
    __tablename__ = "question_papers"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="University Question Paper")
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    blueprint_id: Mapped[int] = mapped_column(
        ForeignKey("paper_blueprints.id", ondelete="RESTRICT"), nullable=False
    )
    template_id: Mapped[int | None] = mapped_column(
        ForeignKey("paper_templates.id", ondelete="SET NULL"), nullable=True
    )
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[PaperStatus] = mapped_column(
        Enum(PaperStatus, name="paper_status", create_constraint=True, validate_strings=True),
        nullable=False,
        default=PaperStatus.Draft,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    validation_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONType())
    docx_path: Mapped[str | None] = mapped_column(String(500))
    pdf_path: Mapped[str | None] = mapped_column(String(500))
    document_hash: Mapped[str | None] = mapped_column(String(128))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), nullable=False
    )

    course: Mapped["Course"] = relationship()
    blueprint: Mapped["PaperBlueprint"] = relationship(back_populates="papers")
    template: Mapped["PaperTemplate | None"] = relationship()
    creator: Mapped["User"] = relationship(foreign_keys=[created_by])
    approver: Mapped["User | None"] = relationship(foreign_keys=[approved_by])
    questions: Mapped[list["PaperQuestion"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan"
    )
    documents: Mapped[list["GeneratedDocument"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan"
    )


class PaperQuestion(Base):
    __tablename__ = "paper_questions"
    __table_args__ = (
        UniqueConstraint("paper_id", "question_order", name="uq_paper_question_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    paper_id: Mapped[int] = mapped_column(
        ForeignKey("question_papers.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="RESTRICT"), nullable=False
    )
    section_name: Mapped[str] = mapped_column(String(100), nullable=False)
    question_order: Mapped[int] = mapped_column(Integer, nullable=False)
    marks: Mapped[int] = mapped_column(Integer, nullable=False)
    is_optional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    custom_label: Mapped[str | None] = mapped_column(String(30), nullable=True)

    paper: Mapped["QuestionPaper"] = relationship(back_populates="questions")
    question: Mapped["Question"] = relationship(back_populates="paper_links")


class GeneratedDocument(Base):
    __tablename__ = "generated_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    paper_id: Mapped[int] = mapped_column(
        ForeignKey("question_papers.id", ondelete="CASCADE"), nullable=False
    )
    doc_type: Mapped[str] = mapped_column(String(20), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    generated_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    generated_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)

    paper: Mapped["QuestionPaper"] = relationship(back_populates="documents")
    generator: Mapped["User"] = relationship()


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSONType(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    performed_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONType())
    timestamp: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)

    performer: Mapped["User"] = relationship()
