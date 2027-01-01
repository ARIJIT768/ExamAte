import hashlib
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from documents.docling_service import normalize_profile
from documents.models import Document, DocumentVersion, ProcessingJob
from documents.services import EICAR_SIGNATURE, generate_stored_filename, sanitize_filename
from documents.tasks import ingest_document_with_docling_task


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class Command(BaseCommand):
    help = "Recursively discover and queue local *.pdf files for Docling structured conversion."

    def add_arguments(self, parser):
        parser.add_argument("--path", required=True, help="Root folder containing PDFs to ingest.")
        parser.add_argument("--dry-run", action="store_true", help="Discover and validate PDFs without mutating DB or queuing.")
        parser.add_argument(
            "--profile",
            default=None,
            choices=["balanced", "digital_pdf_fast", "scanned_pdf"],
            help="Docling conversion profile.",
        )
        parser.add_argument("--pipeline-version", default=None, help="Pipeline version string override.")
        parser.add_argument(
            "--visibility",
            default=Document.Visibility.PRIVATE,
            choices=[c[0] for c in Document.Visibility.choices],
            help="Access visibility scope for created documents.",
        )
        parser.add_argument(
            "--rights-status",
            default=Document.RightsStatus.REVIEW_REQUIRED,
            choices=[c[0] for c in Document.RightsStatus.choices],
            help="Rights verification status.",
        )
        parser.add_argument("--license-name", default="", help="Optional license label (e.g. CC-BY-4.0).")
        parser.add_argument("--retain-source", action="store_true", help="Retain source PDF after conversion.")

    def handle(self, *args, **options):
        root = Path(options["path"]).expanduser().resolve()
        if not root.exists() or not root.is_dir():
            raise CommandError(f"Directory does not exist: {root}")

        dry_run = bool(options["dry_run"])
        profile = normalize_profile(options["profile"])
        pipeline_version = (options["pipeline_version"] or getattr(settings, "DOCLING_PIPELINE_VERSION", "docling-2-v1")).strip()
        max_bytes = int(getattr(settings, "DOCLING_MAX_FILE_MB", 100)) * 1024 * 1024

        pdf_paths = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf")
        counts = {"queued": 0, "skipped": 0, "rejected": 0, "failed": 0}

        for pdf_path in pdf_paths:
            try:
                size = pdf_path.stat().st_size
                if size <= 0 or size > max_bytes:
                    counts["rejected"] += 1
                    self.stdout.write(f"REJECTED (size): {pdf_path}")
                    continue

                with open(pdf_path, "rb") as fh:
                    head = fh.read(5)
                    sample = head + fh.read(2 * 1024 * 1024)
                if head != b"%PDF-" or EICAR_SIGNATURE in sample:
                    counts["rejected"] += 1
                    self.stdout.write(f"REJECTED (invalid PDF/malware): {pdf_path}")
                    continue

                try:
                    import pymupdf

                    pm = pymupdf.open(str(pdf_path))
                    page_cnt = pm.page_count
                    pm.close()
                    if page_cnt <= 0:
                        raise ValueError("zero pages")
                except Exception:
                    counts["rejected"] += 1
                    self.stdout.write(f"REJECTED (corrupt PDF): {pdf_path}")
                    continue

                sha = _sha256_file(pdf_path)

                already_done = DocumentVersion.objects.filter(
                    source_sha256=sha,
                    pipeline_version=pipeline_version,
                    profile=profile,
                    status__in=[
                        DocumentVersion.Status.COMPLETED,
                        DocumentVersion.Status.PARTIAL_SUCCESS,
                    ],
                ).exists()
                if already_done:
                    counts["skipped"] += 1
                    self.stdout.write(f"SKIPPED (unchanged sha256={sha[:12]}): {pdf_path}")
                    continue

                if dry_run:
                    counts["queued"] += 1
                    self.stdout.write(f"DRY-RUN QUEUE: {pdf_path} (sha256={sha[:12]})")
                    continue

                clean_name = sanitize_filename(pdf_path.name)
                doc = Document.objects.filter(content_sha256=sha, source_type=Document.SourceType.LOCAL_BATCH).first()
                if doc is None:
                    doc = Document.objects.create(
                        owner=None,
                        title=pdf_path.stem[:255],
                        source_type=Document.SourceType.LOCAL_BATCH,
                        original_filename=clean_name,
                        stored_filename=generate_stored_filename(),
                        file_size=size,
                        content_sha256=sha,
                        document_category=Document.Category.REFERENCE,
                        visibility=options["visibility"],
                        rights_status=options["rights_status"],
                        rights_attested=True,
                        rights_attested_at=timezone.now(),
                        license_name=options["license_name"],
                        processing_status=Document.ProcessingStatus.QUEUED,
                        ingestion_stage="QUEUED",
                    )
                    with open(pdf_path, "rb") as fh:
                        doc.file.save(doc.stored_filename, ContentFile(fh.read()), save=True)
                elif not doc.file:
                    with open(pdf_path, "rb") as fh:
                        doc.file.save(doc.stored_filename, ContentFile(fh.read()), save=True)

                job = ProcessingJob.objects.create(
                    document=doc,
                    status=ProcessingJob.Status.QUEUED,
                    stage="QUEUED",
                    progress=0,
                )
                async_res = ingest_document_with_docling_task.delay(
                    str(doc.id),
                    str(job.id),
                    profile=profile,
                    pipeline_version=pipeline_version,
                    retain_source_pdf=bool(options["retain_source"]),
                )
                job.celery_task_id = getattr(async_res, "id", "") or ""
                job.save(update_fields=["celery_task_id"])
                counts["queued"] += 1
                self.stdout.write(f"QUEUED: {pdf_path} -> doc={doc.id} job={job.id}")
            except Exception as exc:
                counts["failed"] += 1
                self.stderr.write(f"FAILED: {pdf_path} ({exc})")

        self.stdout.write(
            self.style.SUCCESS(
                f"Batch summary: queued={counts['queued']} skipped={counts['skipped']} "
                f"rejected={counts['rejected']} failed={counts['failed']}"
            )
        )
