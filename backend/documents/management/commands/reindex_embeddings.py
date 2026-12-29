from django.conf import settings
from django.core.management.base import BaseCommand

from documents.models import Document
from documents.tasks import reindex_document_embeddings_task


class Command(BaseCommand):
    help = "Re-index DocumentChunk embeddings for the active EMBEDDING_MODEL_NAME and EMBEDDING_MODEL_VERSION."

    def add_arguments(self, parser):
        parser.add_argument("--document-id", type=str, default=None, help="Optional specific Document UUID.")
        parser.add_argument("--async", dest="run_async", action="store_true", help="Dispatch via Celery.")

    def handle(self, *args, **options):
        model_name = getattr(settings, "EMBEDDING_MODEL_NAME", "gemini-embedding-001")
        model_version = getattr(settings, "EMBEDDING_MODEL_VERSION", "v1")
        qs = Document.objects.filter(processing_status=Document.ProcessingStatus.COMPLETED)
        if options["document_id"]:
            qs = qs.filter(id=options["document_id"])

        count = 0
        for doc in qs:
            if options["run_async"]:
                reindex_document_embeddings_task.delay(str(doc.id), model_name, model_version)
            else:
                reindex_document_embeddings_task(str(doc.id), model_name, model_version)
            count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Processed {count} document(s) for embedding model {model_name}@{model_version}."
            )
        )
