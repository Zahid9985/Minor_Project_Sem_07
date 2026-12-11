import enum


class UserRole(str, enum.Enum):
    admin = "admin"
    faculty = "faculty"
    reviewer = "reviewer"


class QuestionType(str, enum.Enum):
    MCQ = "MCQ"
    Short = "Short"
    Descriptive = "Descriptive"
    Numerical = "Numerical"


class BloomLevel(str, enum.Enum):
    Remember = "Remember"
    Understand = "Understand"
    Apply = "Apply"
    Analyze = "Analyze"
    Evaluate = "Evaluate"
    Create = "Create"


class Difficulty(str, enum.Enum):
    Easy = "Easy"
    Medium = "Medium"
    Hard = "Hard"


class QuestionStatus(str, enum.Enum):
    Draft = "Draft"
    Under_Validation = "Under_Validation"
    Invalid = "Invalid"
    AI_Corrected = "AI_Corrected"
    Approved = "Approved"
    Rejected = "Rejected"
    Archived = "Archived"


class PaperStatus(str, enum.Enum):
    Draft = "Draft"
    Validated = "Validated"
    Finalized = "Finalized"
