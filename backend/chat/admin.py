from django.contrib import admin

from .models import Conversation, Message, MessageSource


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "subject", "created_at", "updated_at")
    search_fields = ("title", "owner__email", "subject__name")
    list_filter = ("subject",)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("conversation", "sender", "mode", "ai_model", "created_at")
    list_filter = ("sender", "mode")


@admin.register(MessageSource)
class MessageSourceAdmin(admin.ModelAdmin):
    list_display = ("document_name", "page_number", "relevance_score", "message")
