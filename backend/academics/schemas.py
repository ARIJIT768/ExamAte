from typing import Literal

from pydantic import BaseModel, Field, model_validator


QuestionTypeLiteral = Literal[
    "mcq_or_1mark",
    "short_answer",
    "long_answer",
    "numerical",
    "case_study",
]


class ExamSectionSchema(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    instructions: str = Field(default="", max_length=500)
    question_count: int = Field(ge=1, le=50)
    required_attempts: int = Field(ge=1, le=50)
    marks_each: int = Field(ge=1, le=50)
    question_type: QuestionTypeLiteral = "short_answer"

    @model_validator(mode="after")
    def check_attempts(self):
        if self.required_attempts > self.question_count:
            raise ValueError(
                f"Section '{self.name}': required_attempts ({self.required_attempts}) "
                f"cannot exceed question_count ({self.question_count})."
            )
        return self

    @property
    def section_total_marks(self) -> int:
        return self.required_attempts * self.marks_each


class ExamBlueprintSchema(BaseModel):
    blueprint_id: str = Field(min_length=2, max_length=80)
    duration_minutes: int = Field(ge=15, le=360)
    maximum_marks: int = Field(ge=5, le=200)
    sections: list[ExamSectionSchema] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_total_marks(self):
        computed = sum(sec.section_total_marks for sec in self.sections)
        if computed != self.maximum_marks:
            raise ValueError(
                f"Blueprint '{self.blueprint_id}': sum of section marks ({computed}) "
                f"must equal maximum_marks ({self.maximum_marks})."
            )
        return self
