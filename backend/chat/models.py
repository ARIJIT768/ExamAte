import uuid

from django.conf import settings
from django.db import models


class Conversation(models.Model):
    """Subject-scoped private chat conversation owned by a student."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversations",
    )
    title = models.CharField(max_length=255, default="New Study Session")
    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    selected_documents = models.ManyToManyField(
        "documents.Document",
        blank=True,
        related_name="conversations",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["owner", "-updated_at"]),
            models.Index(fields=["owner", "subject"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.owner.email})"


class Message(models.Model):
    """Individual message inside a Conversation."""

    class Sender(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"
        SYSTEM = "system", "System"

    class GroundingStatus(models.TextChoices):
        GROUNDED = "grounded", "Grounded"
        PARTIALLY_GROUNDED = "partially_grounded", "Partially Grounded"
        INSUFFICIENT_SOURCES = "insufficient_sources", "Insufficient Sources"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.CharField(max_length=20, choices=Sender.choices, db_index=True)
    content = models.TextField()
    mode = models.CharField(max_length=32, default="normal")
    ai_model = models.CharField(max_length=100, blank=True)
    has_sufficient_context = models.BooleanField(default=True)
    grounding_status = models.CharField(
        max_length=32,
        choices=GroundingStatus.choices,
        default=GroundingStatus.GROUNDED,
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["conversation", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"[{self.sender}] {self.content[:50]}"


class MessageSource(models.Model):
    """Source citation linking an AI assistant message to a specific PDF document, chunk, and page."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        related_name="sources",
    )
    document = models.ForeignKey(
        "documents.Document",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cited_in_messages",
    )
    chunk_id = models.CharField(max_length=64, blank=True, default="")
    document_name = models.CharField(max_length=255)
    page_number = models.PositiveIntegerField()
    chunk_index = models.PositiveIntegerField(default=0)
    relevance_score = models.FloatField(default=0.0)
    snippet = models.TextField(blank=True)

    class Meta:
        ordering = ["-relevance_score", "page_number"]

    def __str__(self) -> str:
        return f"{self.document_name} (p.{self.page_number})"
