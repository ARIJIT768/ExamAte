from django.db.models import Q, QuerySet
from rest_framework import permissions

from .models import Document, DocumentShare


def get_accessible_documents_queryset(user) -> QuerySet[Document]:
    """
    Return the strict QuerySet of Documents the authenticated user is permitted to read.
    A document is accessible iff:
    1. The user owns it.
    2. An explicit DocumentShare record exists for the user.
    3. Visibility is GROUP, group_share_approved is True, and the user's StudentProfile
       matches the document's course and semester (or subject).
    """
    if not user or not user.is_authenticated:
        return Document.objects.none()

    access_filter = Q(owner=user) | Q(shares__shared_with=user)

    profile = getattr(user, "profile", None)
    if profile and profile.course_id:
        group_filter = Q(
            visibility=Document.Visibility.GROUP,
            group_share_approved=True,
            course_id=profile.course_id,
        )
        if profile.current_semester_id:
            group_filter &= Q(semester_id=profile.current_semester_id) | Q(semester__isnull=True)
        access_filter |= group_filter

    return (
        Document.objects.filter(access_filter)
        .select_related("owner", "course", "semester", "subject")
        .distinct()
    )


def can_user_access_document(user, document: Document) -> bool:
    """Strict backend object-level permission check for reading a Document."""
    if not user or not user.is_authenticated:
        return False
    if document.owner_id == user.id:
        return True
    if DocumentShare.objects.filter(document=document, shared_with=user).exists():
        return True

    if (
        document.visibility == Document.Visibility.GROUP
        and document.group_share_approved
        and document.course_id
    ):
        profile = getattr(user, "profile", None)
        if profile and profile.course_id == document.course_id:
            if document.semester_id is None or profile.current_semester_id == document.semester_id:
                return True
    return False


class IsDocumentAccessible(permissions.BasePermission):
    """Allow read access only to document owner or authorized recipients."""

    def has_object_permission(self, request, view, obj: Document):
        return can_user_access_document(request.user, obj)


class IsDocumentOwner(permissions.BasePermission):
    """Allow mutating/sharing/deleting only by the document owner."""

    def has_object_permission(self, request, view, obj: Document):
        return bool(request.user and request.user.is_authenticated and obj.owner_id == request.user.id)
