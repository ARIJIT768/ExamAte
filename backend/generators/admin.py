from django.contrib import admin

from .models import (
    AnswerEvaluation,
    Flashcard,
    FlashcardSet,
    GeneratedNote,
    GenerationJob,
    QuestionPaper,
    QuestionPaperItem,
)


@admin.register(GenerationJob)
class GenerationJobAdmin(admin.ModelAdmin):
    list_display = ("job_type", "owner", "subject", "status", "created_at", "completed_at")
    list_filter = ("job_type", "status")


@admin.register(QuestionPaper)
class QuestionPaperAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "subject", "blueprint_id", "maximum_marks", "grounding_status", "created_at")
    list_filter = ("grounding_status", "difficulty")


@admin.register(QuestionPaperItem)
class QuestionPaperItemAdmin(admin.ModelAdmin):
    list_display = ("paper", "section_name", "question_number", "marks", "unit_number")


@admin.register(GeneratedNote)
class GeneratedNoteAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "subject", "grounding_status", "created_at")


@admin.register(FlashcardSet)
class FlashcardSetAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "subject", "created_at")


@admin.register(Flashcard)
class FlashcardAdmin(admin.ModelAdmin):
    list_display = ("flashcard_set", "order_index", "difficulty", "mastered")


@admin.register(AnswerEvaluation)
class AnswerEvaluationAdmin(admin.ModelAdmin):
    list_display = ("owner", "subject", "indicative_score", "max_marks", "created_at")
