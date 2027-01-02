from django.urls import path

from .views import (
    EvaluateAnswerView,
    ExamAnswerView,
    MCQGenerateView,
    PracticeQuestionsView,
    RevisionNotesView,
    SummariseView,
)

urlpatterns = [
    path("summarise/", SummariseView.as_view(), name="ai-summarise"),
    path("mcqs/", MCQGenerateView.as_view(), name="ai-mcqs"),
    path("revision-notes/", RevisionNotesView.as_view(), name="ai-revision-notes"),
    path("practice-questions/", PracticeQuestionsView.as_view(), name="ai-practice-questions"),
    path("exam-answer/", ExamAnswerView.as_view(), name="ai-exam-answer"),
    path("evaluate-answer/", EvaluateAnswerView.as_view(), name="ai-evaluate-answer"),
]
