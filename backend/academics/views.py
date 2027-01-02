from django.db.models import Q
from rest_framework import generics, permissions

from .models import (
    College,
    Course,
    ExamPattern,
    Regulation,
    Semester,
    Subject,
    Unit,
    University,
)
from .serializers import (
    CollegeSerializer,
    CourseSerializer,
    ExamPatternSerializer,
    RegulationSerializer,
    SemesterSerializer,
    SubjectSerializer,
    UnitSerializer,
    UniversitySerializer,
)


class UniversityListView(generics.ListAPIView):
    """List active universities (publicly accessible for registration)."""

    permission_classes = [permissions.AllowAny]
    serializer_class = UniversitySerializer
    queryset = University.objects.filter(is_active=True)


class RegulationListView(generics.ListAPIView):
    """List curriculum regulations optionally filtered by university."""

    permission_classes = [permissions.AllowAny]
    serializer_class = RegulationSerializer

    def get_queryset(self):
        qs = Regulation.objects.select_related("university").filter(is_active=True)
        university_id = self.request.query_params.get("university")
        if university_id:
            qs = qs.filter(university_id=university_id)
        return qs


class CollegeListView(generics.ListAPIView):
    """List colleges optionally filtered by university."""

    permission_classes = [permissions.AllowAny]
    serializer_class = CollegeSerializer

    def get_queryset(self):
        qs = College.objects.select_related("university").filter(is_active=True)
        university_id = self.request.query_params.get("university")
        if university_id:
            qs = qs.filter(university_id=university_id)
        return qs


class CourseListView(generics.ListAPIView):
    """List active courses optionally filtered by university or regulation."""

    permission_classes = [permissions.AllowAny]
    serializer_class = CourseSerializer

    def get_queryset(self):
        qs = Course.objects.select_related("university", "regulation").filter(is_active=True)
        university_id = self.request.query_params.get("university")
        regulation_id = self.request.query_params.get("regulation")
        if university_id:
            qs = qs.filter(university_id=university_id)
        if regulation_id:
            qs = qs.filter(regulation_id=regulation_id)
        return qs


class SemesterListView(generics.ListAPIView):
    """List semesters optionally filtered by course."""

    permission_classes = [permissions.AllowAny]
    serializer_class = SemesterSerializer

    def get_queryset(self):
        qs = Semester.objects.select_related("course", "academic_year").all()
        course_id = self.request.query_params.get("course")
        if course_id:
            qs = qs.filter(course_id=course_id)
        return qs


class SubjectListView(generics.ListAPIView):
    """List subjects filtered by semester, course, or search query."""

    permission_classes = [permissions.AllowAny]
    serializer_class = SubjectSerializer

    def get_queryset(self):
        qs = (
            Subject.objects.select_related(
                "semester",
                "semester__course",
                "regulation",
                "syllabus",
            )
            .prefetch_related("units__learning_outcomes")
            .all()
        )
        semester_id = self.request.query_params.get("semester")
        course_id = self.request.query_params.get("course")
        semester_number = self.request.query_params.get("semester_number")
        search = self.request.query_params.get("search")

        if semester_id:
            qs = qs.filter(semester_id=semester_id)
        if course_id:
            qs = qs.filter(semester__course_id=course_id)
        if semester_number:
            qs = qs.filter(semester__number=semester_number)
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(code__icontains=search))
        return qs


class UnitListView(generics.ListAPIView):
    """List normalized syllabus units and learning outcomes for a subject."""

    permission_classes = [permissions.AllowAny]
    serializer_class = UnitSerializer

    def get_queryset(self):
        qs = Unit.objects.select_related("subject").prefetch_related("learning_outcomes").all()
        subject_id = self.request.query_params.get("subject")
        if subject_id:
            qs = qs.filter(subject_id=subject_id)
        return qs


class ExamPatternListView(generics.ListAPIView):
    """List exam patterns filtered by university, regulation, or course."""

    permission_classes = [permissions.AllowAny]
    serializer_class = ExamPatternSerializer

    def get_queryset(self):
        qs = ExamPattern.objects.select_related("university", "regulation", "course").order_by("name")
        university_id = self.request.query_params.get("university")
        course_id = self.request.query_params.get("course")
        regulation_id = self.request.query_params.get("regulation")
        if university_id:
            qs = qs.filter(university_id=university_id)
        if course_id:
            qs = qs.filter(Q(course_id=course_id) | Q(course__isnull=True))
        if regulation_id:
            qs = qs.filter(Q(regulation_id=regulation_id) | Q(regulation__isnull=True))
        return qs
