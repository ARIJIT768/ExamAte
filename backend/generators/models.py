import uuid

from django.conf import settings
from django.db import models


class GenerationJob(models.Model):
    """Tracks asynchronous or synchronous structured AI generation jobs."""

    class JobType(models.TextChoices):
        QUESTION_PAPER = "question_paper", "Mock Question Paper"
        NOTES = "notes", "Structured Unit Notes"
        FLASHCARDS = "flashcards", "Flashcard Set"
        EVALUATION = "evaluation", "Answer Evaluation"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="generation_jobs",
    )
    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    job_type = models.CharField(max_length=32, choices=JobType.choices, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED, db_index=True)
    celery_task_id = models.CharField(max_length=255, blank=True)
    result_id = models.UUIDField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class QuestionPaper(models.Model):
    """Validated structured mock examination paper generated against an ExamPattern blueprint."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="question_papers",
    )
    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="question_papers",
    )
    exam_pattern = models.ForeignKey(
        "academics.ExamPattern",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="question_papers",
    )
    title = models.CharField(max_length=255)
    blueprint_id = models.CharField(max_length=80, default="makaut_btech_70_v1")
    duration_minutes = models.PositiveSmallIntegerField(default=180)
    maximum_marks = models.PositiveSmallIntegerField(default=70)
    difficulty = models.CharField(max_length=20, default="medium")
    source_grounded = models.BooleanField(default=True)
    grounding_status = models.CharField(max_length=32, default="grounded")
    validation_report = models.JSONField(default=dict, blank=True)
    ai_model = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.maximum_marks} marks)"


class QuestionPaperItem(models.Model):
    """Individual validated question inside a QuestionPaper."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    paper = models.ForeignKey(
        QuestionPaper,
        on_delete=models.CASCADE,
        related_name="items",
    )
    section_index = models.PositiveSmallIntegerField(default=0)
    section_name = models.CharField(max_length=150)
    section_instructions = models.CharField(max_length=500, blank=True)
    required_attempts = models.PositiveSmallIntegerField(default=1)
    question_number = models.CharField(max_length=24)
    question_text = models.TextField()
    question_type = models.CharField(max_length=32, default="short_answer")
    marks = models.PositiveSmallIntegerField(default=5)
    unit_number = models.PositiveSmallIntegerField(null=True, blank=True)
    unit_title = models.CharField(max_length=255, blank=True)
    difficulty = models.CharField(max_length=20, default="medium")
    options = models.JSONField(default=list, blank=True)
    correct_answer = models.TextField(blank=True)
    marking_rubric = models.JSONField(default=list, blank=True)
    source_chunk_ids = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["section_index", "question_number"]

    def __str__(self) -> str:
        return f"{self.paper.title} - {self.question_number}"


class GeneratedNote(models.Model):
    """Persistent structured revision note generated from syllabus & study PDFs."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="generated_notes",
    )
    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="generated_notes",
    )
    unit = models.ForeignKey(
        "academics.Unit",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="generated_notes",
    )
    title = models.CharField(max_length=255)
    content_json = models.JSONField(default=dict)
    source_chunk_ids = models.JSONField(default=list, blank=True)
    grounding_status = models.CharField(max_length=32, default="grounded")
    ai_model = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


class FlashcardSet(models.Model):
    """Collection of active-recall flashcards for a subject."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="flashcard_sets",
    )
    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="flashcard_sets",
    )
    title = models.CharField(max_length=255)
    grounding_status = models.CharField(max_length=32, default="grounded")
    ai_model = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class Flashcard(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    flashcard_set = models.ForeignKey(
        FlashcardSet,
        on_delete=models.CASCADE,
        related_name="cards",
    )
    order_index = models.PositiveSmallIntegerField(default=0)
    front = models.TextField()
    back = models.TextField()
    hint = models.TextField(blank=True)
    difficulty = models.CharField(max_length=20, default="medium")
    mastered = models.BooleanField(default=False)
    source_chunk_ids = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["order_index"]


class AnswerEvaluation(models.Model):
    """Structured rubric evaluation and mistake tracking for student practice answers."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="answer_evaluations",
    )
    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="answer_evaluations",
    )
    question = models.TextField()
    student_answer = models.TextField()
    max_marks = models.PositiveSmallIntegerField(default=10)
    indicative_score = models.FloatField(default=0.0)
    evaluation_json = models.JSONField(default=dict)
    missing_points = models.JSONField(default=list, blank=True)
    source_chunk_ids = models.JSONField(default=list, blank=True)
    ai_model = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
