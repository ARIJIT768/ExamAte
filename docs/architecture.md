# ExamMate — Architecture Overview

ExamMate is built as a security-first modular monolith separating synchronous web/API requests, asynchronous PDF processing, semantic retrieval (RAG), and the React SPA.

## System Architecture

```mermaid
flowchart LR
    U[Student Browser / Mobile] -->|HTTPS / REST + JWT| R[React + Vite Frontend]
    R -->|/api/*| D[Django REST API]
    D -->|Auth, Academics, Docs, Chat| DB[(SQLite Dev / PostgreSQL Prod)]
    D -->|Private PDF Storage| FS[(Private Media / Object Storage)]
    D -->|Queue PDF Task| RED[(Redis Broker)]
    RED --> C[Celery Worker]
    C -->|Extract Text + Chunk| FS
    C -->|Embed Chunks| GEM[Google Gemini API]
    C -->|Save Chunks + Vectors| DB
    D -->|Permission-Filtered RAG + Prompt| GEM
```

## Backend Apps (`backend/`)

1. **`accounts`**: Custom email-based `User` model (`student`, `admin` roles), `StudentProfile`, registration, JWT login/refresh/logout blacklisting, profile updates, password change.
2. **`academics`**: Configurable academic hierarchy (`University`, `College`, `AcademicYear`, `Course`, `Semester`, `Subject`, `Syllabus`, `ExamPattern`) with `seed_makaut` management command.
3. **`documents`**: Secure PDF upload validation (`%PDF-` header, size, page cap), UUID-based private storage, strict object-level access (`private`, explicit `DocumentShare`, and explicitly confirmed `group` sharing), PyMuPDF text extraction, scanned PDF detection, sentence/paragraph-aware chunking, and Celery `ProcessingJob` tracking.
4. **`ai_engine`**: Official `google-genai` SDK integration (`gemini-2.5-flash` + `gemini-embedding-001`), hybrid semantic + keyword retrieval strictly filtered by `get_accessible_documents_queryset(user)`, untrusted-context prompt isolation, and exam-prep modes (`normal`, `exam_10`, `short_2`, `short_5`, `summary`, `mcq`, `revision_notes`, `practice`, `evaluate`).
5. **`chat`**: Subject-scoped `Conversation`, `Message`, and `MessageSource` persistence with bounded history windows and strict owner-only permissions.

## Cross-Student Data Isolation

- Uploaded PDFs are stored under non-predictable UUID paths (`private_documents/<owner_uuid>/<random_uuid>.pdf`) and are never served via public `MEDIA_URL`.
- Downloads require authentication and pass `can_user_access_document(user, document)` plus path-traversal verification (`Path.is_relative_to(MEDIA_ROOT)`).
- RAG chunk retrieval queries `get_accessible_documents_queryset(user)` on every request so revoked shares and private PDFs of other students are immediately excluded.
