from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


def _coerce_str(value: Any) -> str:
    """Coerce scalar values or None returned by LLMs into trimmed strings."""
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        return str(value).strip()
    return str(value).strip()


def _coerce_str_list(value: Any) -> list[str]:
    """Coerce None or a single string value into a normalized list of non-empty strings."""
    if value is None:
        return []
    if isinstance(value, str):
        return [line.strip() for line in value.splitlines() if line.strip()]
    if isinstance(value, list):
        return [str(item).strip() for item in value if item is not None and str(item).strip()]
    text = str(value).strip()
    return [text] if text else []


def _coerce_difficulty(value: Any) -> str:
    """Normalize difficulty labels returned by small LLMs to easy/medium/hard."""
    normalized = str(value or "").strip().lower()
    if normalized in {"easy", "medium", "hard"}:
        return normalized
    if normalized in {"moderate", "normal", "average"}:
        return "medium"
    if normalized in {"basic", "simple", "beginner"}:
        return "easy"
    if normalized in {"difficult", "tough", "advanced", "challenging"}:
        return "hard"
    return "medium"


class GeneratedQuestionItemSchema(BaseModel):
    question_number: str = Field(min_length=1, max_length=24)
    question_text: str = Field(min_length=5)
    marks: int = Field(ge=1, le=50)
    unit_number: int | None = None
    unit_title: str = ""
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    question_type: str = "short_answer"
    options: list[str] = Field(default_factory=list)
    correct_answer: str = ""
    marking_rubric: list[str] = Field(default_factory=list)
    source_chunk_ids: list[str] = Field(default_factory=list)

    @field_validator("question_number", "unit_title", "question_type", "correct_answer", mode="before")
    @classmethod
    def normalize_strings(cls, v: Any) -> str:
        return _coerce_str(v)

    @field_validator("options", "marking_rubric", "source_chunk_ids", mode="before")
    @classmethod
    def normalize_lists(cls, v: Any) -> list[str]:
        return _coerce_str_list(v)

    @field_validator("difficulty", mode="before")
    @classmethod
    def normalize_difficulty(cls, v: Any) -> str:
        return _coerce_difficulty(v)


class GeneratedSectionSchema(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    instructions: str = ""
    marks_each: int = Field(ge=1, le=50)
    required_attempts: int = Field(ge=1, le=50)
    question_count: int = Field(ge=1, le=50)
    questions: list[GeneratedQuestionItemSchema] = Field(min_length=1)

    @field_validator("name", "instructions", mode="before")
    @classmethod
    def normalize_strings(cls, v: Any) -> str:
        return _coerce_str(v)


class QuestionPaperSchema(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    subject_code: str = ""
    subject_name: str = ""
    blueprint_id: str = "makaut_btech_70_v1"
    duration_minutes: int = Field(ge=15, le=360)
    maximum_marks: int = Field(ge=5, le=200)
    sections: list[GeneratedSectionSchema] = Field(min_length=1)

    @field_validator("title", "subject_code", "subject_name", "blueprint_id", mode="before")
    @classmethod
    def normalize_strings(cls, v: Any) -> str:
        return _coerce_str(v)


class NoteDefinitionSchema(BaseModel):
    term: str
    definition: str


class GeneratedNoteSchema(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    unit_title: str = ""
    important_definitions: list[NoteDefinitionSchema] = Field(default_factory=list)
    key_formulas_or_algorithms: list[str] = Field(default_factory=list)
    core_concepts: list[str] = Field(default_factory=list)
    worked_examples: list[str] = Field(default_factory=list)
    exam_tips: list[str] = Field(default_factory=list)
    source_chunk_ids: list[str] = Field(default_factory=list)

    @field_validator("title", "unit_title", mode="before")
    @classmethod
    def normalize_strings(cls, v: Any) -> str:
        return _coerce_str(v)

    @field_validator(
        "key_formulas_or_algorithms",
        "core_concepts",
        "worked_examples",
        "exam_tips",
        "source_chunk_ids",
        mode="before",
    )
    @classmethod
    def normalize_lists(cls, v: Any) -> list[str]:
        return _coerce_str_list(v)


class FlashcardItemSchema(BaseModel):
    front: str = Field(min_length=3)
    back: str = Field(min_length=2)
    hint: str = ""
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    source_chunk_ids: list[str] = Field(default_factory=list)

    @field_validator("front", "back", "hint", mode="before")
    @classmethod
    def normalize_strings(cls, v: Any) -> str:
        return _coerce_str(v)

    @field_validator("source_chunk_ids", mode="before")
    @classmethod
    def normalize_lists(cls, v: Any) -> list[str]:
        return _coerce_str_list(v)

    @field_validator("difficulty", mode="before")
    @classmethod
    def normalize_difficulty(cls, v: Any) -> str:
        return _coerce_difficulty(v)


class FlashcardSetSchema(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    cards: list[FlashcardItemSchema] = Field(min_length=1)


class RubricCriterionScoreSchema(BaseModel):
    criterion: str
    score: float
    max_score: float
    feedback: str


class AnswerEvaluationSchema(BaseModel):
    indicative_score: float = Field(ge=0)
    max_marks: int = Field(ge=1, le=50)
    conceptual_correctness: str
    missing_points: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    suggested_improvements: list[str] = Field(default_factory=list)
    rubric_breakdown: list[RubricCriterionScoreSchema] = Field(default_factory=list)
    advisory_disclaimer: str = (
        "Advisory AI practice feedback only; does not predict official MAKAUT examination marks."
    )
    source_chunk_ids: list[str] = Field(default_factory=list)

    @field_validator("missing_points", "strengths", "suggested_improvements", "source_chunk_ids", mode="before")
    @classmethod
    def normalize_lists(cls, v: Any) -> list[str]:
        return _coerce_str_list(v)
