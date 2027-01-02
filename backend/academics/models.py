import uuid

from django.core.exceptions import ValidationError
from django.db import models

from .schemas import ExamBlueprintSchema


class University(models.Model):
    """University entity (e.g., MAKAUT)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)
    short_name = models.CharField(max_length=50, db_index=True)
    code = models.CharField(max_length=32, unique=True)
    location = models.CharField(max_length=255, blank=True)
    website = models.URLField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Universities"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.short_name} - {self.name}"


class Regulation(models.Model):
    """Academic curriculum regulation (e.g., MAKAUT R2018 vs R2023/R2024)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    university = models.ForeignKey(
        University,
        on_delete=models.CASCADE,
        related_name="regulations",
    )
    code = models.CharField(max_length=32, db_index=True)
    name = models.CharField(max_length=150)
    effective_from_year = models.PositiveSmallIntegerField(default=2018)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("university", "code")]
        ordering = ["-effective_from_year", "code"]

    def __str__(self) -> str:
        return f"{self.university.short_name} {self.code}"


class College(models.Model):
    """Affiliated college under a university."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    university = models.ForeignKey(
        University,
        on_delete=models.CASCADE,
        related_name="colleges",
    )
    name = models.CharField(max_length=255, db_index=True)
    code = models.CharField(max_length=64, blank=True)
    city = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("university", "name")]
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.university.short_name})"


class AcademicYear(models.Model):
    """Academic session year (e.g., 2025-2026)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    label = models.CharField(max_length=32, unique=True)
    start_year = models.PositiveSmallIntegerField()
    end_year = models.PositiveSmallIntegerField()
    is_current = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-start_year"]

    def __str__(self) -> str:
        return self.label


class Course(models.Model):
    """Degree / branch program (e.g., B.Tech CSE)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    university = models.ForeignKey(
        University,
        on_delete=models.CASCADE,
        related_name="courses",
    )
    regulation = models.ForeignKey(
        Regulation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courses",
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=64, db_index=True)
    branch = models.CharField(max_length=120, blank=True)
    duration_years = models.PositiveSmallIntegerField(default=4)
    total_semesters = models.PositiveSmallIntegerField(default=8)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        unique_together = [("university", "code", "branch")]
        ordering = ["name", "branch"]

    def __str__(self) -> str:
        return f"{self.name} ({self.branch})" if self.branch else self.name


class Semester(models.Model):
    """Semester belonging to a course."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="semesters",
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="semesters",
    )
    number = models.PositiveSmallIntegerField(db_index=True)
    name = models.CharField(max_length=64)

    class Meta:
        unique_together = [("course", "number")]
        ordering = ["course", "number"]

    def __str__(self) -> str:
        return f"{self.course} - {self.name}"


class Subject(models.Model):
    """Academic subject in a semester."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    semester = models.ForeignKey(
        Semester,
        on_delete=models.CASCADE,
        related_name="subjects",
    )
    regulation = models.ForeignKey(
        Regulation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subjects",
    )
    name = models.CharField(max_length=200, db_index=True)
    code = models.CharField(max_length=64, db_index=True)
    credits = models.DecimalField(max_digits=4, decimal_places=1, default=3.0)
    description = models.TextField(blank=True)
    is_elective = models.BooleanField(default=False)

    class Meta:
        unique_together = [("semester", "code")]
        ordering = ["semester__number", "code"]

    def __str__(self) -> str:
        return f"{self.code}: {self.name}"


class Syllabus(models.Model):
    """Structured syllabus modules for a subject."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subject = models.OneToOneField(
        Subject,
        on_delete=models.CASCADE,
        related_name="syllabus",
    )
    title = models.CharField(max_length=255)
    modules_summary = models.TextField(blank=True)
    modules = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Syllabi"

    def __str__(self) -> str:
        return f"Syllabus: {self.subject.code}"


class Unit(models.Model):
    """Normalized syllabus unit/module under a Subject."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="units",
    )
    unit_number = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    topics = models.JSONField(default=list, blank=True)
    contact_hours = models.PositiveSmallIntegerField(default=8)
    weightage_percent = models.PositiveSmallIntegerField(default=20)

    class Meta:
        unique_together = [("subject", "unit_number")]
        ordering = ["subject", "unit_number"]

    def __str__(self) -> str:
        return f"{self.subject.code} Unit {self.unit_number}: {self.title}"


class LearningOutcome(models.Model):
    """Course/Unit Learning Outcome (CO) mapped to Bloom's taxonomy."""

    class BloomLevel(models.TextChoices):
        REMEMBER = "remember", "Remember"
        UNDERSTAND = "understand", "Understand"
        APPLY = "apply", "Apply"
        ANALYZE = "analyze", "Analyze"
        EVALUATE = "evaluate", "Evaluate"
        CREATE = "create", "Create"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    unit = models.ForeignKey(
        Unit,
        on_delete=models.CASCADE,
        related_name="learning_outcomes",
    )
    code = models.CharField(max_length=32)
    description = models.TextField()
    bloom_level = models.CharField(
        max_length=20,
        choices=BloomLevel.choices,
        default=BloomLevel.UNDERSTAND,
    )

    class Meta:
        unique_together = [("unit", "code")]
        ordering = ["unit", "code"]

    def __str__(self) -> str:
        return f"{self.code} ({self.unit.subject.code})"


class ExamPattern(models.Model):
    """University/course examination structure with validated Pydantic blueprint support."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    university = models.ForeignKey(
        University,
        on_delete=models.CASCADE,
        related_name="exam_patterns",
    )
    regulation = models.ForeignKey(
        Regulation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exam_patterns",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exam_patterns",
    )
    name = models.CharField(max_length=150)
    blueprint_id = models.CharField(max_length=80, blank=True, db_index=True)
    total_marks = models.PositiveSmallIntegerField(default=100)
    external_marks = models.PositiveSmallIntegerField(default=70)
    internal_marks = models.PositiveSmallIntegerField(default=30)
    duration_minutes = models.PositiveSmallIntegerField(default=180)
    structure = models.JSONField(default=dict, blank=True)
    is_validated_blueprint = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    def get_validated_blueprint(self) -> ExamBlueprintSchema:
        """Return a validated ExamBlueprintSchema from structure or synthesize a deterministic default."""
        raw = self.structure or {}
        if isinstance(raw, dict) and "sections" in raw:
            payload = {
                "blueprint_id": raw.get("blueprint_id") or self.blueprint_id or f"pattern_{self.id}",
                "duration_minutes": raw.get("duration_minutes") or self.duration_minutes,
                "maximum_marks": raw.get("maximum_marks") or self.external_marks,
                "sections": raw["sections"],
            }
            return ExamBlueprintSchema.model_validate(payload)

        # Fallback for legacy free-form Group A/B/C dicts
        return ExamBlueprintSchema(
            blueprint_id=self.blueprint_id or "makaut_btech_70_v1",
            duration_minutes=self.duration_minutes,
            maximum_marks=self.external_marks or 70,
            sections=[
                {
                    "name": "Group A (Multiple Choice / Very Short)",
                    "instructions": "Answer all 10 questions",
                    "question_count": 10,
                    "required_attempts": 10,
                    "marks_each": 1,
                    "question_type": "mcq_or_1mark",
                },
                {
                    "name": "Group B (Short Answer)",
                    "instructions": "Answer any three questions",
                    "question_count": 5,
                    "required_attempts": 3,
                    "marks_each": 5,
                    "question_type": "short_answer",
                },
                {
                    "name": "Group C (Long Answer)",
                    "instructions": "Answer any three questions",
                    "question_count": 5,
                    "required_attempts": 3,
                    "marks_each": 15,
                    "question_type": "long_answer",
                },
            ],
        )

    def clean(self):
        super().clean()
        if isinstance(self.structure, dict) and "sections" in self.structure:
            try:
                bp = self.get_validated_blueprint()
                self.blueprint_id = bp.blueprint_id
                self.is_validated_blueprint = True
            except Exception as exc:
                raise ValidationError({"structure": f"Invalid exam blueprint structure: {exc}"}) from exc

    def __str__(self) -> str:
        return f"{self.university.short_name} - {self.name}"
