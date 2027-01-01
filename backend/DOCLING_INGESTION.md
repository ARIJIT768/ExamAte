# ExamAte Docling PDF Ingestion & Structured Conversion

## Architecture Summary
- **Backend API (`Django + DRF`):** `/api/ingestion/` endpoints handle authenticated PDF uploads, admin-only SSRF-safe direct PDF URL imports, job status polling, artifact listing/downloading (JSON, Markdown, Chunks JSONL, Manifest, Image Assets, ZIP), and versioned reprocessing.
- **Background Worker (`Celery + Redis + Docling`):** Heavy conversion runs asynchronously via `documents.tasks.ingest_document_with_docling_task`, keeping a process-wide cached `DocumentConverter` instance (`docling==2.159.2`, CPU mode, `RapidOcrOptions(backend="onnxruntime")`).
- **Zero AI Provider Cost:** Ingestion and `HybridChunker` chunking run completely locally with zero Gemini, OpenRouter, Cloudflare, or hosted embedding calls.

## Dependencies
- Web/API lightweight deps: `backend/requirements.txt`
- Heavy Docling worker deps (local/worker env, kept separate from Render 512 MB free web tier): `backend/requirements-ingestion.txt` (`docling==2.159.2`, CPU `torch`, `torchvision`, `onnxruntime`).

## Environment Variables
```env
DOCLING_ENABLED=true
DOCLING_PROFILE=balanced
DOCLING_PIPELINE_VERSION=docling-2-v1
DOCLING_MAX_FILE_MB=100
DOCLING_MAX_PAGES=1500
DOCLING_DOCUMENT_TIMEOUT_SECONDS=900
DOCLING_WORKER_CONCURRENCY=1
DOCLING_GENERATE_PICTURE_IMAGES=true
DOCLING_USE_EMBEDDED_PICTURE_IMAGES=true
DOCLING_IMAGES_SCALE=1.5
DOCLING_HEADING_HIERARCHY=true
DOCLING_REMOTE_SERVICES=false

INGESTION_RETAIN_SOURCE_PDF=false
INGESTION_ALLOW_URL_IMPORT=true
INGESTION_ALLOW_HTTP_URLS=false
INGESTION_URL_DOMAIN_ALLOWLIST=
INGESTION_MAX_REDIRECTS=3
INGESTION_DOWNLOAD_TIMEOUT_SECONDS=120
INGESTION_GENERATE_CHUNKS=true
INGESTION_CHUNK_MAX_TOKENS=512
```

## Starting Django, Redis, and Celery Worker
```bash
# 1. Start Redis (if local)
redis-server

# 2. Apply migrations & start Django API
cd backend
python manage.py migrate
python manage.py runserver 0.0.0.0:8000

# 3. Start bounded-concurrency Celery worker for Docling PDF conversion
celery -A config worker -l info --concurrency=1
```

## Batch-Ingesting a Local PDF Folder
```bash
cd backend
python manage.py ingest_pdfs --path ./books --dry-run
python manage.py ingest_pdfs --path ./books --profile balanced --retain-source
```
