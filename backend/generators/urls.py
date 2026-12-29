from django.urls import path

from .views import (
    AnswerEvaluationListCreateView,
    FlashcardSetDetailView,
    FlashcardSetListCreateView,
    FlashcardToggleMasteredView,
    GeneratedNoteDetailView,
    GeneratedNoteListCreateView,
    QuestionPaperDetailView,
    QuestionPaperListCreateView,
)

urlpatterns = [
    path("question-papers/", QuestionPaperListCreateView.as_view(), name="generator-paper-list"),
    path("question-papers/<uuid:id>/", QuestionPaperDetailView.as_view(), name="generator-paper-detail"),
    path("notes/", GeneratedNoteListCreateView.as_view(), name="generator-notes-list"),
    path("notes/<uuid:id>/", GeneratedNoteDetailView.as_view(), name="generator-notes-detail"),
    path("flashcards/", FlashcardSetListCreateView.as_view(), name="generator-flashcards-list"),
    path("flashcards/<uuid:id>/", FlashcardSetDetailView.as_view(), name="generator-flashcards-detail"),
    path("flashcards/cards/<uuid:id>/mastered/", FlashcardToggleMasteredView.as_view(), name="generator-flashcard-mastered"),
    path("evaluations/", AnswerEvaluationListCreateView.as_view(), name="generator-evaluations-list"),
]
