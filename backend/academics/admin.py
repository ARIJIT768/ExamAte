from django.contrib import admin

from .models import (
    AcademicYear,
    College,
    Course,
    ExamPattern,
    LearningOutcome,
    Regulation,
    Semester,
    Subject,
    Syllabus,
    Unit,
    University,
)


@admin.register(University)
class UniversityAdmin(admin.ModelAdmin):
    list_display = ("short_name", "name", "code", "location", "is_active")
    search_fields = ("name", "short_name", "code")
    list_filter = ("is_active",)


@admin.register(Regulation)
class RegulationAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "university", "effective_from_year", "is_active")
    list_filter = ("university", "is_active")
    search_fields = ("code", "name")


@admin.register(College)
class CollegeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "university", "city", "is_active")
    search_fields = ("name", "code", "city")
    list_filter = ("university", "is_active")


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ("label", "start_year", "end_year", "is_current")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "branch", "code", "university", "regulation", "total_semesters", "is_active")
    search_fields = ("name", "branch", "code")
    list_filter = ("university", "regulation", "is_active")


@admin.register(Semester)
class SemesterAdmin(admin.ModelAdmin):
    list_display = ("course", "number", "name", "academic_year")
    list_filter = ("course", "number")


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "semester", "regulation", "credits", "is_elective")
    search_fields = ("code", "name")
    list_filter = ("semester__course", "semester__number", "regulation", "is_elective")


@admin.register(Syllabus)
class SyllabusAdmin(admin.ModelAdmin):
    list_display = ("subject", "title", "updated_at")
    search_fields = ("subject__code", "subject__name", "title")


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ("subject", "unit_number", "title", "contact_hours", "weightage_percent")
    list_filter = ("subject__semester__course", "subject__semester__number")
    search_fields = ("subject__code", "title")


@admin.register(LearningOutcome)
class LearningOutcomeAdmin(admin.ModelAdmin):
    list_display = ("code", "unit", "bloom_level")
    list_filter = ("bloom_level",)


@admin.register(ExamPattern)
class ExamPatternAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "blueprint_id",
        "university",
        "regulation",
        "course",
        "external_marks",
        "is_validated_blueprint",
    )
    list_filter = ("university", "regulation", "is_validated_blueprint")
