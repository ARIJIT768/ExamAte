from django.urls import path

from .views import (
    CollegeListView,
    CourseListView,
    ExamPatternListView,
    RegulationListView,
    SemesterListView,
    SubjectListView,
    UnitListView,
    UniversityListView,
)

urlpatterns = [
    path("universities/", UniversityListView.as_view(), name="university-list"),
    path("regulations/", RegulationListView.as_view(), name="regulation-list"),
    path("colleges/", CollegeListView.as_view(), name="college-list"),
    path("courses/", CourseListView.as_view(), name="course-list"),
    path("semesters/", SemesterListView.as_view(), name="semester-list"),
    path("subjects/", SubjectListView.as_view(), name="subject-list"),
    path("units/", UnitListView.as_view(), name="unit-list"),
    path("exam-patterns/", ExamPatternListView.as_view(), name="exam-pattern-list"),
]
