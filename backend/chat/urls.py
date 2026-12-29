from django.urls import path

from .views import (
    ConversationDetailView,
    ConversationListCreateView,
    ConversationMessagesView,
    ConversationStreamView,
)

urlpatterns = [
    path("conversations/", ConversationListCreateView.as_view(), name="conversation-list-create"),
    path("conversations/<uuid:id>/", ConversationDetailView.as_view(), name="conversation-detail"),
    path("conversations/<uuid:id>/messages/", ConversationMessagesView.as_view(), name="conversation-messages"),
    path("conversations/<uuid:id>/stream/", ConversationStreamView.as_view(), name="conversation-stream"),
]
