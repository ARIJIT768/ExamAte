import json

from django.conf import settings
from django.db import transaction
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import Subject
from accounts.permissions import IsEmailVerifiedForAI
from ai_engine.client import GeminiConfigurationError, GeminiRateLimitError, GeminiServiceError
from ai_engine.services import run_rag_query
from ai_engine.throttles import AIRateThrottle
from ai_gateway.ledger import QuotaExceededError
from documents.permissions import get_accessible_documents_queryset
from .models import Conversation, Message, MessageSource
from .permissions import IsConversationOwner
from .serializers import (
    ConversationCreateUpdateSerializer,
    ConversationSerializer,
    MessageSerializer,
    SendMessageSerializer,
)


def _prepare_conversation_turn(request, conv: Conversation, data: dict):
    subject = conv.subject
    if data.get("subject_id"):
        subject = Subject.objects.filter(id=data["subject_id"]).first()
        if subject and conv.subject_id != subject.id:
            conv.subject = subject
            conv.save(update_fields=["subject"])

    if data.get("document_ids") is not None:
        doc_ids = [str(d) for d in data["document_ids"]]
        conv.selected_documents.set(
            get_accessible_documents_queryset(request.user).filter(id__in=doc_ids)
        )
    else:
        permitted_ids = set(
            get_accessible_documents_queryset(request.user).values_list("id", flat=True)
        )
        doc_ids = [str(d.id) for d in conv.selected_documents.all() if d.id in permitted_ids]

    window = getattr(settings, "CHAT_HISTORY_WINDOW", 8)
    prior_messages = list(conv.messages.order_by("-created_at")[:window])
    prior_messages.reverse()
    history_payload = [
        {"sender": m.sender, "content": m.content}
        for m in prior_messages
        if m.sender in (Message.Sender.USER, Message.Sender.ASSISTANT)
    ]
    return subject, doc_ids, history_payload


def _persist_turn(conv: Conversation, data: dict, ai_result) -> tuple[Message, Message]:
    with transaction.atomic():
        user_msg = Message.objects.create(
            conversation=conv,
            sender=Message.Sender.USER,
            content=data["content"],
            mode=data["mode"],
        )
        assistant_msg = Message.objects.create(
            conversation=conv,
            sender=Message.Sender.ASSISTANT,
            content=ai_result.answer,
            mode=data["mode"],
            ai_model=ai_result.model,
            has_sufficient_context=ai_result.has_sufficient_context,
            grounding_status=ai_result.grounding_status,
        )

        source_objs = [
            MessageSource(
                message=assistant_msg,
                document_id=src.document_id,
                chunk_id=src.chunk_id,
                document_name=src.document_name,
                page_number=src.page_number,
                chunk_index=src.chunk_index,
                relevance_score=src.score,
                snippet=src.snippet,
            )
            for src in ai_result.sources
        ]
        if source_objs:
            MessageSource.objects.bulk_create(source_objs)

        if conv.title == "New Study Session" and conv.messages.count() <= 2:
            snippet_title = data["content"].strip().splitlines()[0][:70]
            if len(data["content"].strip()) > 70:
                snippet_title += "..."
            conv.title = snippet_title or "Study Session"
            conv.save(update_fields=["title", "updated_at"])
        else:
            conv.save(update_fields=["updated_at"])

    assistant_msg = Message.objects.prefetch_related("sources").get(id=assistant_msg.id)
    return user_msg, assistant_msg


class ConversationListCreateView(generics.ListCreateAPIView):
    """
    GET: List conversations owned by the authenticated student.
    POST: Create a new conversation.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ConversationCreateUpdateSerializer
        return ConversationSerializer

    def get_queryset(self):
        qs = (
            Conversation.objects.filter(owner=self.request.user)
            .select_related("subject")
            .prefetch_related("selected_documents")
        )
        subject_id = self.request.query_params.get("subject")
        if subject_id:
            qs = qs.filter(subject_id=subject_id)
        return qs

    def create(self, request, *args, **kwargs):
        serializer = ConversationCreateUpdateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        conv = serializer.save()
        return Response(
            ConversationSerializer(conv).data,
            status=status.HTTP_201_CREATED,
        )


class ConversationDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, rename/update, or delete an owned conversation."""

    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "id"

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return ConversationCreateUpdateSerializer
        return ConversationSerializer

    def get_object(self):
        conv = get_object_or_404(
            Conversation.objects.select_related("subject").prefetch_related("selected_documents"),
            id=self.kwargs["id"],
        )
        if not IsConversationOwner().has_object_permission(self.request, self, conv):
            self.permission_denied(self.request, message="You do not have permission to access this conversation.")
        return conv

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = ConversationCreateUpdateSerializer(
            instance,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        conv = serializer.save()
        return Response(ConversationSerializer(conv).data, status=status.HTTP_200_OK)


class ConversationMessagesView(APIView):
    """
    GET: Retrieve ordered message history for an owned conversation.
    POST: Send a student message, run permission-filtered RAG + ai_gateway, and store response + verified sources.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsEmailVerifiedForAI()]
        return super().get_permissions()

    def get_throttles(self):
        if self.request.method == "POST":
            return [AIRateThrottle()]
        return super().get_throttles()

    def _get_owned_conversation(self, request, conv_id) -> Conversation:
        conv = get_object_or_404(
            Conversation.objects.select_related("subject").prefetch_related("selected_documents"),
            id=conv_id,
        )
        if not IsConversationOwner().has_object_permission(request, self, conv):
            self.permission_denied(request, message="You do not have permission to access this conversation.")
        return conv

    def get(self, request, id):
        conv = self._get_owned_conversation(request, id)
        messages = conv.messages.prefetch_related("sources").all()
        return Response(MessageSerializer(messages, many=True).data, status=status.HTTP_200_OK)

    def post(self, request, id):
        conv = self._get_owned_conversation(request, id)
        serializer = SendMessageSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        subject, doc_ids, history_payload = _prepare_conversation_turn(request, conv, data)
        idempotency_key = request.headers.get("Idempotency-Key")

        try:
            ai_result = run_rag_query(
                user=request.user,
                question=data["content"],
                mode=data["mode"],
                subject=subject,
                document_ids=doc_ids or None,
                history=history_payload,
                extra_params=data.get("extra_params"),
                idempotency_key=idempotency_key,
            )
        except QuotaExceededError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_402_PAYMENT_REQUIRED)
        except GeminiConfigurationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except GeminiRateLimitError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        except GeminiServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        user_msg, assistant_msg = _persist_turn(conv, data, ai_result)
        return Response(
            {
                "conversation": ConversationSerializer(conv).data,
                "user_message": MessageSerializer(user_msg).data,
                "assistant_message": MessageSerializer(assistant_msg).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ConversationStreamView(APIView):
    """
    POST: Server-Sent Events (SSE) streaming chat endpoint for low-TTFT progressive responses.
    """

    permission_classes = [permissions.IsAuthenticated, IsEmailVerifiedForAI]
    throttle_classes = [AIRateThrottle]

    def post(self, request, id):
        conv = get_object_or_404(
            Conversation.objects.select_related("subject").prefetch_related("selected_documents"),
            id=id,
        )
        if not IsConversationOwner().has_object_permission(request, self, conv):
            self.permission_denied(request, message="You do not have permission to access this conversation.")

        serializer = SendMessageSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        subject, doc_ids, history_payload = _prepare_conversation_turn(request, conv, data)
        idempotency_key = request.headers.get("Idempotency-Key")

        def event_stream():
            try:
                ai_result = run_rag_query(
                    user=request.user,
                    question=data["content"],
                    mode=data["mode"],
                    subject=subject,
                    document_ids=doc_ids or None,
                    history=history_payload,
                    extra_params=data.get("extra_params"),
                    idempotency_key=idempotency_key,
                )
            except Exception as exc:
                yield f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n"
                return

            user_msg, assistant_msg = _persist_turn(conv, data, ai_result)
            meta = {
                "grounding_status": ai_result.grounding_status,
                "model": ai_result.model,
                "has_sufficient_context": ai_result.has_sufficient_context,
            }
            yield f"event: meta\ndata: {json.dumps(meta)}\n\n"

            # Stream response in crisp token chunks
            words = ai_result.answer.split(" ")
            chunk_size = 6
            for idx in range(0, len(words), chunk_size):
                piece = " ".join(words[idx : idx + chunk_size])
                if idx + chunk_size < len(words):
                    piece += " "
                yield f"event: token\ndata: {json.dumps({'delta': piece})}\n\n"

            done_payload = {
                "conversation": ConversationSerializer(conv).data,
                "user_message": MessageSerializer(user_msg).data,
                "assistant_message": MessageSerializer(assistant_msg).data,
            }
            yield f"event: done\ndata: {json.dumps(done_payload, default=str)}\n\n"

        response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response
