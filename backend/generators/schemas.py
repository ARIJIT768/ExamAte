from typing import Literal

from pydantic import BaseModel, Field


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


class GeneratedSectionSchema(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    instructions: str = ""
    marks_each: int = Field(ge=1, le=50)
    required_attempts: int = Field(ge=1, le=50)
    question_count: int = Field(ge=1, le=50)
    questions: list[GeneratedQuestionItemSchema] = Field(min_length=1)


class QuestionPaperSchema(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    subject_code: str = ""
    subject_name: str = ""
    blueprint_id: str = "makaut_btech_70_v1"
    duration_minutes: int = Field(ge=15, le=360)
    maximum_marks: int = Field(ge=5, le=200)
    sections: list[GeneratedSectionSchema] = Field(min_length=1)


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


class FlashcardItemSchema(BaseModel):
    front: str = Field(min_length=3)
    back: str = Field(min_length=2)
    hint: str = ""
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    source_chunk_ids: list[str] = Field(default_factory=list)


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
