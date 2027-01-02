from rest_framework import serializers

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


class UniversitySerializer(serializers.ModelSerializer):
    class Meta:
        model = University
        fields = ["id", "name", "short_name", "code", "location", "website", "is_active"]


class RegulationSerializer(serializers.ModelSerializer):
    university_name = serializers.CharField(source="university.short_name", read_only=True)

    class Meta:
        model = Regulation
        fields = [
            "id",
            "university",
            "university_name",
            "code",
            "name",
            "effective_from_year",
            "description",
            "is_active",
        ]


class CollegeSerializer(serializers.ModelSerializer):
    university_name = serializers.CharField(source="university.short_name", read_only=True)

    class Meta:
        model = College
        fields = ["id", "university", "university_name", "name", "code", "city", "is_active"]


class AcademicYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicYear
        fields = ["id", "label", "start_year", "end_year", "is_current"]


class CourseSerializer(serializers.ModelSerializer):
    university_name = serializers.CharField(source="university.short_name", read_only=True)
    regulation_code = serializers.CharField(source="regulation.code", read_only=True)

    class Meta:
        model = Course
        fields = [
            "id",
            "university",
            "university_name",
            "regulation",
            "regulation_code",
            "name",
            "code",
            "branch",
            "duration_years",
            "total_semesters",
            "is_active",
        ]


class SemesterSerializer(serializers.ModelSerializer):
    course_name = serializers.CharField(source="course.__str__", read_only=True)
    academic_year_label = serializers.CharField(source="academic_year.label", read_only=True)

    class Meta:
        model = Semester
        fields = ["id", "course", "course_name", "academic_year", "academic_year_label", "number", "name"]


class LearningOutcomeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningOutcome
        fields = ["id", "code", "description", "bloom_level"]


class UnitSerializer(serializers.ModelSerializer):
    learning_outcomes = LearningOutcomeSerializer(many=True, read_only=True)

    class Meta:
        model = Unit
        fields = [
            "id",
            "subject",
            "unit_number",
            "title",
            "description",
            "topics",
            "contact_hours",
            "weightage_percent",
            "learning_outcomes",
        ]


class SyllabusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Syllabus
        fields = ["id", "title", "modules_summary", "modules", "updated_at"]


class SubjectSerializer(serializers.ModelSerializer):
    semester_number = serializers.IntegerField(source="semester.number", read_only=True)
    semester_name = serializers.CharField(source="semester.name", read_only=True)
    course_id = serializers.UUIDField(source="semester.course_id", read_only=True)
    course_name = serializers.CharField(source="semester.course.__str__", read_only=True)
    regulation_code = serializers.CharField(source="regulation.code", read_only=True)
    syllabus = SyllabusSerializer(read_only=True)
    units = UnitSerializer(many=True, read_only=True)

    class Meta:
        model = Subject
        fields = [
            "id",
            "semester",
            "semester_number",
            "semester_name",
            "course_id",
            "course_name",
            "regulation",
            "regulation_code",
            "name",
            "code",
            "credits",
            "description",
            "is_elective",
            "syllabus",
            "units",
        ]


class ExamPatternSerializer(serializers.ModelSerializer):
    university_name = serializers.CharField(source="university.short_name", read_only=True)
    regulation_code = serializers.CharField(source="regulation.code", read_only=True)
    blueprint = serializers.SerializerMethodField()

    class Meta:
        model = ExamPattern
        fields = [
            "id",
            "university",
            "university_name",
            "regulation",
            "regulation_code",
            "course",
            "name",
            "blueprint_id",
            "total_marks",
            "external_marks",
            "internal_marks",
            "duration_minutes",
            "structure",
            "blueprint",
            "is_validated_blueprint",
            "description",
        ]

    def get_blueprint(self, obj: ExamPattern) -> dict:
        try:
            return obj.get_validated_blueprint().model_dump()
        except Exception:
            return {}
