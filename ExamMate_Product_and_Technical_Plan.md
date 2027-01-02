# ExamMate — Product, Business & Technical Blueprint

**Document version:** 2.1 (Native Kotlin Android + Django REST Architecture)  
**Updated:** 2 January 2027 (updated from v2.0, 28 December 2026)  
**Initial market:** Higher-education students in India, beginning with a focused MAKAUT pilot  
**Current baseline:** Working v1 backend (`Django 5.1 + DRF`, `Celery + Redis`, `PyMuPDF`, `google-genai`, `SQLite/PostgreSQL`) + legacy React/Vite prototype in `frontend/`  
**Target v2 architecture:** Native **Kotlin + Jetpack Compose** Android app consuming the Django DRF modular monolith (`pgvector`, provider-neutral `ai_gateway`, usage ledger & budget guard, Pydantic-validated structured generation, and deterministic WeasyPrint PDF exports)

---

## 1. Executive Summary & Current Baseline

ExamMate is a university-aware study platform that turns a student's syllabus, lecture notes, permitted textbooks, class materials, and previous-year question papers (PYQs) into a personalized study workspace.

It helps a student:

1. Ask questions answered strictly from the correct university, course, semester, subject, unit, and authorized uploaded sources.
2. Generate notes, topic explanations, flashcards, revision plans, quizzes, and mock examinations.
3. Generate question papers that follow a selected examination blueprint, including marks, sections, difficulty, topic coverage, and duration.
4. Evaluate practice answers against a marking rubric and show exactly which source material supports the feedback.
5. Export validated study materials and mock papers as clean, consistent PDFs.

### 1.1 The Differentiator

Generic AI chatbots do not know whether a student belongs to MAKAUT, VTU, Anna University, JNTU, or an autonomous college, nor do they enforce a specific regulation, semester, or syllabus. ExamMate's lasting value is its **structured academic context, verified source library, and deterministic exam-pattern validation**—not raw access to an LLM.

### 1.2 Core Engineering Principle

**AI generates structured content; deterministic application code validates, assembles, and renders the final artifact.**

An AI model returns a validated JSON payload (e.g., a question paper or structured 10-mark answer). Django validates marks, unit coverage, source-chunk citations, and duplicates against the requested blueprint. A deterministic HTML/CSS-to-PDF renderer places approved objects into a fixed template. The model is never asked to design page margins, draw headers, or produce a finished PDF.

### 1.3 What Already Exists vs. What v2 Must Upgrade

Unlike a greenfield concept, ExamMate already has a working v1 codebase in this repository. Upgrading the plan to v2 means building directly on what exists while closing critical production gaps:

| Area | Current v1 Codebase (`ExamMate/`) | Critical Gap for Production Pilot | v2 Upgrade Target |
|---|---|---|---|
| **Auth & Profiles (`accounts`)** | Custom email `User`, `StudentProfile`, JWT rotation + blacklisting, Student/Admin roles | No email verification gate, no device/velocity abuse controls, no age/consent tracking | Verification gate, velocity limits, DPDP consent & 18+ attestation |
| **Academic Catalogue (`academics`)** | `University`, `College`, `AcademicYear`, `Course`, `Semester`, `Subject`, `Syllabus` (`modules` JSON), `ExamPattern` (`structure` JSON), `seed_makaut` | No `Regulation` entity (e.g., R2018 vs R2024); `ExamPattern.structure` is unvalidated free-form JSON | Add `Regulation`, normalized `Unit`/`LearningOutcome`, and validated `ExamBlueprint`/`ExamSection` schemas |
| **Documents & Ingestion (`documents`)** | `Document`, `DocumentShare`, `DocumentChunk`, `ProcessingJob`; UUID paths, `%PDF-` magic check, PyMuPDF chunking, `scanned_unsupported` detection | `DocumentChunk.embedding` is a `JSONField`; local storage only; scanned PDFs stop at `scanned_unsupported` | Migrate embeddings to `pgvector` with multi-model versioning; add S3/R2 storage & credit-gated OCR |
| **RAG & AI (`ai_engine`, `chat`)** | `google-genai` SDK (`gemini-2.5-flash`, `gemini-embedding-001`), 9 exam modes, `<academic_context_data>` isolation, `numpy` in-memory cosine + keyword hybrid search | **Single-provider lock-in**; `O(N)` Python cosine loop won't scale; Gemini free-tier terms restrict consumer/under-18 use; raw Markdown output | Refactor `ai_engine/client.py` into provider-neutral `ai_gateway`; add `pgvector` + FTS hybrid search; enforce Pydantic JSON schemas & citation verification |
| **Quotas & Cost Control** | Basic DRF throttles (`ai_engine/throttles.py`) | No per-student credit ledger, no reserve/settle/refund, no global provider budget guard or circuit breaker | Implement `UsageAccount`, `UsageLedgerEntry`, `UsageReservation`, and provider circuit breakers |
| **Client App (`frontend/` -> `android/`)** | Legacy React + Vite + TypeScript web prototype (`frontend/`) | Not a native mobile experience; lacks offline study cache, native PDF share/print, and mobile-first UX | Replace web frontend with a **Native Kotlin + Jetpack Compose** Android app (`android/`) consuming existing DRF/OpenAPI endpoints |
| **PDF & Exports** | Not yet implemented | Students cannot download formatted mock papers or revision packs | Add `exports` app with WeasyPrint HTML/CSS templates, KaTeX/math support, and Celery render jobs |

### 1.4 Reality Check About Free AI

Free provider quotas are not a dependable production budget. They can be reduced, changed, exhausted, or restricted by terms of service. ExamMate must therefore have:

- A quota and usage ledger per student (`reserve -> settle -> refund`).
- A global budget for every provider and model.
- Model routing based on task, quality, remaining quota, latency, and policy eligibility.
- A queue and graceful fallback when a provider is unavailable.
- A paid path before meaningful growth.

---

## 2. Product Scope and User Experience

### 2.1 Target Users

Start with a narrow group instead of trying to support every university on day one:

- **Initial pilot:** MAKAUT students, starting with 1–2 departments (Computer Science & Engineering and Information Technology) across 2–3 semesters. This keeps syllabi, subjects, and blueprints manageable and verifiable.
- **Later expansion:** Other MAKAUT departments (ECE, EE, ME), other West Bengal universities, and autonomous colleges across India.

University, college, regulation, course, and semester selection must remain structured database foreign keys—never inferred from free-text prompts.

### 2.2 Main Modules

| Module | What the student can do | Status & v2 Goal |
|---|---|---|
| **Academic profile** | Select university, college, program, regulation, semester, and subjects | **v1 built**; v2 adds `Regulation` & multi-profile switching for electives |
| **Study library** | Upload PDFs (`notes`, `pyq`, `university_paper`, `syllabus`, `reference`, `assignment`), share via email or approved group | **v1 built**; v2 adds S3/R2 private storage, malware scanning, & optional OCR |
| **AI tutor (`chat`)** | Ask questions grounded in selected course material with 9 study modes and page citations | **v1 built**; v2 adds SSE streaming, strict citation verification, & `pgvector` retrieval |
| **Notes & flashcards generator** | Create unit-wise summaries, definitions, formula sheets, and recall flashcards | **v1 partial** (Markdown via chat); v2 adds structured JSON + persistent library |
| **Question & mock exam engine** | Generate topic-wise questions or full timed papers following an admin-defined `ExamBlueprint` | **v2 core** (Pydantic validation + blueprint coverage checks) |
| **Answer evaluator** | Submit an answer and receive rubric-based feedback grounded in source material | **v1 prompt mode**; v2 adds structured rubric scoring & mistake tracking |
| **Export center (`exports`)** | Download mock papers, answer keys, and revision notes as printable PDFs | **v2 core** (WeasyPrint HTML/CSS templates + Celery async jobs) |
| **Usage & admin dashboard** | View remaining credits, job status, and (for admins) provider health and unit costs | **v2 core** (required before multi-student pilot) |

### 2.3 Pilot Release Scope (v1.5 -> v2.0)

Prioritize completing the core vertical loop before adding secondary features:

1. Harden existing auth, academic catalogue (`Regulation` + `Unit`), and `pgvector` hybrid retrieval.
2. Replace direct Gemini calls in `ai_engine/client.py` with the provider-neutral `ai_gateway` + usage ledger.
3. Ship structured JSON generation for **Mock Question Papers** and **Topic Question Sets** validated against `ExamBlueprint`.
4. Ship **Deterministic PDF Export** (`exports`) for mock papers, answer keys, and unit notes.
5. Ship student credit visibility and admin provider/cost dashboards.

Postpone iOS native apps, a full web SPA rewrite, voice tutors, social feeds, and automated multi-university scraping until the MAKAUT Android pilot validates retention and unit economics.

---

## 3. AI Provider Strategy: What Is Actually Free & Permitted?

Provider quotas and model availability change frequently. The following shortlist is based on official documentation checked on **27 December 2026**. Recheck current terms, model licences, region restrictions, and dashboard limits before enabling any provider in production.

### 3.1 Provider Comparison

| Provider | Free access currently documented | Best possible ExamMate use | Production assessment |
|---|---|---|---|
| **Cloudflare Workers AI** | 10,000 Neurons/day on Free Workers plan; requests above allocation require Paid plan ($0.011 / 1,000 Neurons) | Light generation, classification, embeddings, and an initial controlled pilot after checking model terms | **Best candidate** to evaluate as a user-facing low-volume starting provider. Daily allowance is shared at account level, not per student. |
| **OpenRouter free models** | `:free` variants have 20 RPM and 50 RPD account limit (rises to 1,000 RPD after qualifying credit purchase) | Experimentation, low-volume fallback, and model comparison | Not a dependable free production backbone. Terms and underlying model licences must be checked. |
| **GroqCloud** | Free developer-plan limits shown by model/org in dashboard (RPM, RPD, TPM, TPD) | Developer testing and model-quality evaluation | **Do not assume consumer app use is permitted.** Services Agreement states Cloud/AI Model Services are not for consumer use. Obtain written clarification first. |
| **Gemini Developer API** | Free input/output quotas vary by model and project | Internal prototyping only (currently wired in v1 `ai_engine/client.py`) | **Significant restrictions:** Additional Terms specify professional/business use, not consumer use, and clients must not be directed to under-18s. Unpaid prompts/outputs may be used to improve Google products and reviewed by humans. **Do not send private student uploads to the unpaid tier.** |
| **NVIDIA NIM API Catalog** | Free hosted endpoints for prototyping via NVIDIA Developer Program | Testing structured output, document understanding, and model quality | Development/evaluation only; NVIDIA API Trial Terms restrict trial use from production. |
| **Cohere** | Trial keys: 1,000 API calls/month, 20 chat RPM | Testing embeddings, reranking, and selected language tasks | Trial capacity is not a public application allowance; production is metered/paid. |
| **Cerebras** | $5 trial credit after adding verified payment method (expires in 30 days) | Short-term benchmarking of fast open models | Not a permanently renewing free tier. |
| **Mistral** | Documented Free mode does not include API usage (returns HTTP 402 without plan/credits) | Paid provider candidate later | Exclude from free-tier plan. |
| **Hugging Face Inference** | Free users receive no monthly inference-provider credits | Model discovery and paid inference integration | Not a free shared backend. |
| **SambaNova / Together / Perplexity** | Require payment method / credit purchase (occasional expiring sign-up credits) | Paid inference or later search-grounded features | Not recurring free capacity. |

### 3.2 Recommended Provider Rollout

1. **Development & Internal Benchmarking (Now):**
   - Keep `google-genai` behind an adapter for local dev/non-sensitive test fixtures (`fixtures/generate_sample_pdf.py`) only.
   - Evaluate Cloudflare Workers AI, OpenRouter, Cohere, and NVIDIA NIM against a 50–100 question MAKAUT golden evaluation set for structured JSON reliability, citation adherence, and latency.
2. **Private Campus Pilot (Next):**
   - Route public pilot traffic through **Cloudflare Workers AI** (or a low-cost paid tier with explicit data-privacy terms) so private student PDFs are never sent to an unpaid tier that trains on user data.
   - Keep OpenRouter `:free` or paid credits as a tightly capped secondary fallback.
   - **Block Groq and unpaid Gemini from public student traffic** unless written commercial/consumer clearance is obtained.
3. **Growth Phase:**
   - Add a budgeted paid provider (e.g., Paid Gemini API with zero-data-retention terms, Paid Cloudflare Workers AI, or Together/Mistral) and fund it via ExamMate Plus subscriptions before raising free student quotas.

### 3.3 API Key & Account Rules

- Never create multiple free accounts, rotate keys, or distribute provider keys across users to bypass rate limits.
- **Never embed provider keys in the Kotlin/Android app** (`BuildConfig`, `local.properties`, `strings.xml`, or APK assets can be decompiled). All inference runs through Django/Celery.

---

## 4. Intelligent AI Gateway & Routing Architecture

Currently, `backend/ai_engine/client.py` calls `genai.Client` directly. In v2, extract this into a provider-neutral `ai_gateway` module (or refactor `ai_engine` into `ai_gateway` + `rag` + `generators`) so models are swappable without touching business logic.

### 4.1 Task Classes

| Task Class | Preferred Processing | Model / Engine Requirement |
|---|---|---|
| `pdf_render` | Deterministic HTML/CSS + WeasyPrint | **No LLM** |
| `text_extraction` | PyMuPDF (`fitz`) + gated Tesseract/OCR fallback | **No LLM** |
| `embedding` | Dedicated, version-pinned embedding model | Embedding model only (never mixed across versions) |
| `tagging_and_metadata` | Regex/rule extraction first; small model only if needed | Small, cheap model |
| `rag_tutor` | Hybrid retrieval + compact context + SSE streaming | Small/medium model with strong instruction following |
| `notes_and_flashcards` | Retrieved unit chunks + Pydantic JSON generation | Medium model |
| `mock_exam` | Blueprint + RAG + Pydantic JSON + deterministic validator | Stronger model with reliable JSON-schema adherence |
| `answer_evaluation` | Rubric + answer key + source context + structured score | Medium/strong model with explicit rubric validation |

### 4.2 Model Capability Registry

Store a database-backed registry (`AIProvider`, `AIModel`, `ProviderHealth`) tracking:

- Provider & model ID, supported task classes, context window, and max output tokens.
- Structured-output / JSON-schema support and embedding dimensions.
- Documented rate limits (RPM, TPM, RPD, Neurons/day) and safety margin (e.g., 80% of hard limit).
- **Policy & data-classification flags:** `allows_consumer_use`, `allows_under_18`, `trains_on_data`, `approved_for_private_uploads`.
- **Live health state:** `healthy`, `throttled` (with `retry_after`), `circuit_open`, `disabled`, or `terms_review_required`.

Never auto-enable newly discovered provider models until their terms and JSON reliability are reviewed.

### 4.3 Routing, Reservation & Fallback Sequence

1. **Authenticate & Authorize:** Verify user, active academic profile, and tenant/document permissions.
2. **Reserve Credits:** Atomically create a `UsageReservation` in PostgreSQL/Redis (`idempotency_key` prevents double-clicks from double-charging).
3. **Budget & Policy Check:** Filter `AIModel` for `task_class`, `healthy` status, `approved_for_private_uploads` (if private chunks are attached), and remaining global provider budget.
4. **Retrieve Context:** Run permission-filtered hybrid search (`pgvector` + PostgreSQL FTS). If evidence score is below threshold, short-circuit with an `insufficient_sources` response and refund credits—do not hallucinate.
5. **Execute & Validate:** Call selected `BaseAIProvider` adapter. Validate output against a Pydantic v2 schema. Verify every returned `source_chunk_id` exists in the retrieved set.
6. **Settle or Refund:**
   - On success: settle `UsageReservation` into `UsageLedgerEntry` with actual tokens/Neurons and estimated cost.
   - On `429`: mark model `throttled`, try next eligible fallback, or queue via Celery.
   - On invalid JSON: run **at most one** constrained repair attempt; if still invalid, fail cleanly and **refund reserved credits**.

---

## 5. Usage Limits, Quotas & Abuse Controls

ExamMate separates **student-facing credits** (predictable UX) from **provider-level budgets** (cost & rate-limit protection).

### 5.1 Student-Facing Quotas (Illustrative Launch Targets)

| Feature | Free Plan | Plus Plan (Target) |
|---|---:|---:|
| RAG tutor turns | 20 / month | 200 / month |
| Structured unit notes | 3 / month | 30 / month |
| Mock question papers | 2 / month | 20 / month |
| Flashcard / quiz sets | 3 / month | 30 / month |
| Uploaded storage | 100 MB (max 50 pages/PDF) | 2 GB (max 300 pages/PDF) |
| OCR pages (scanned PDFs) | 10 pages / month | 200 pages / month |
| PDF exports | 5 / month | 50 / month |

### 5.2 Internal Credit Weights

| Task | Credit Cost |
|---|---:|
| Short RAG question / 2-mark brief | 1 |
| 5-mark / 10-mark exam answer or evaluation | 2 |
| Unit notes / 20-question quiz | 3 |
| Full mock paper + answer key + PDF | 6 |

### 5.3 Provider Guardrails & Abuse Prevention

- **Account verification:** Require verified email (and phone/CAPTCHA on suspicious signup bursts) before granting AI credits.
- **Campus-friendly rate limits:** Combine per-account, per-device-fingerprint, and soft per-IP velocity limits—never hard-ban an IP alone because college hostels and campus Wi-Fi share NAT IPs.
- **Circuit breakers:** Trip provider circuit breaker on consecutive `5xx`/`429` errors; alert admins at 50%, 75%, and 90% of daily/monthly provider budget.
- **Idempotency & caching:** Cache identical/near-identical public-syllabus queries and enforce idempotency keys on generation endpoints.

---

## 6. RAG & Embedding Architecture (Upgrading v1 `ai_engine`)

### 6.1 Fixing the v1 Retrieval Bottleneck

In v1, `DocumentChunk.embedding` is stored as a `JSONField` and `ai_engine/retrieval.py` loads all accessible chunks into Python memory to compute `numpy` cosine similarity. This works for 50 chunks in local SQLite dev, but fails at multi-student scale.

**v2 Migration Plan:**

1. Switch `docker-compose.yml` Postgres image from `postgres:16-alpine` to `pgvector/pgvector:pg16`.
2. Add `django-pgvector` (`VectorField`) and a `SearchVectorField` (PostgreSQL `tsvector` + GIN index) for native hybrid search inside PostgreSQL.
3. **Reciprocal Rank Fusion (RRF):** Combine top-$K$ `pgvector` HNSW cosine results and top-$K$ PostgreSQL `ts_rank_cd` keyword results using RRF, then optionally rerank top candidates.
4. Keep `numpy` fallback **only** when `DATABASE_URL` is SQLite during local unit tests.

### 6.2 Embedding Portability & Versioning (Critical)

Embeddings from different models (`gemini-embedding-001` vs. Cloudflare `@cf/baai/bge-base-en-v1.5` vs. local `bge-small-en-v1.5`) live in incompatible vector spaces. **Never compare vectors from different models.**

To support provider switching without breaking search:

- Store embeddings in a dedicated `ChunkEmbedding` table (or model-versioned columns) keyed by `(chunk_id, embedding_model, embedding_dim, embedding_version)`.
- Pin one active embedding model per deployment environment.
- When changing embedding models, run a background Celery re-indexing job across `DocumentChunk` records before switching the active retrieval model.

### 6.3 Ingestion Pipeline & Gated OCR

```text
Student / admin uploads PDF
  → Extension + %PDF- magic header + size/page check + malware scan
  → Private UUID path in S3 / Cloudflare R2 (local MEDIA_ROOT in dev)
  → Celery ingestion job (duplicate-task protected via ProcessingJob)
  → PyMuPDF text extraction + page-level character density check
  → If scanned (chars/page < threshold):
      - Check user OCR quota & page cap
      - Run Tesseract / vetted OCR if permitted; else mark `scanned_unsupported`
  → Structure-aware chunking (headings, page_start/page_end, token_estimate)
  → Batch embedding generation + tsvector index update
  → PostgreSQL + pgvector ready for hybrid search
```

### 6.4 Academic Source Hierarchy & Grounded Answer Contract

Leverage `Document.document_category` already present in `documents/models.py`, ranked by authority:

1. `syllabus` (Official university syllabus & regulation)
2. `university_paper` / `pyq` (Official/permitted past papers)
3. `reference` (Faculty-approved reference material)
4. `notes` / `assignment` (Student-uploaded notes)

**Grounded Answer Contract:** Every RAG response must return:

- `answer_text` (or structured sections)
- `citations`: list of `{chunk_id, document_id, document_name, page_number, quote_snippet}`
- `grounding_status`: `grounded` | `partially_grounded` | `insufficient_sources`
- **Post-generation verification:** Backend asserts every cited `chunk_id` was in the permission-filtered `RetrievedChunk` set; unverified citations are stripped and flagged.

### 6.5 Multi-Tenancy & Copyright Controls

- Maintain strict permission filtering (`owner`, `DocumentShare`, and `group_share_approved` + matching institution/course/semester) at the SQL queryset level before vector search—preserving the 9 isolation invariants already tested in `backend/tests/`.
- Require an upload rights attestation, provide a takedown/deletion workflow, and keep public university syllabi strictly separated from private student uploads.

---

## 7. Structured Output & Deterministic PDF Engine

### 7.1 Bridging `academics.ExamPattern` to Validated Mock Papers

Currently, `academics.ExamPattern` stores `total_marks`, `external_marks`, `internal_marks`, `duration_minutes`, and an untyped `structure` `JSONField`.

In v2, enforce a strict Pydantic schema (`ExamBlueprintSchema`) on `ExamPattern.structure` (or normalize into `ExamBlueprint` + `ExamSection` models):

```json
{
  "blueprint_id": "makaut_btech_70_v1",
  "duration_minutes": 180,
  "maximum_marks": 70,
  "sections": [
    {
      "name": "Group A (Multiple Choice / Very Short)",
      "instructions": "Answer all 10 questions",
      "question_count": 10,
      "required_attempts": 10,
      "marks_each": 1,
      "question_type": "mcq_or_1mark"
    },
    {
      "name": "Group B (Short Answer)",
      "instructions": "Answer any three questions",
      "question_count": 5,
      "required_attempts": 3,
      "marks_each": 5,
      "question_type": "short_answer"
    },
    {
      "name": "Group C (Long Answer)",
      "instructions": "Answer any three questions",
      "question_count": 5,
      "required_attempts": 3,
      "marks_each": 15,
      "question_type": "long_answer"
    }
  ]
}
```

*(Illustrative template only—verify exact current MAKAUT regulation and subject-specific paper patterns in `seed_makaut` before publishing as official.)*

### 7.2 Deterministic Paper Validation Rules

Before saving or rendering a generated paper, Django validates:

1. Sum of `(required_attempts * marks_each)` equals `maximum_marks`.
2. Section `question_count` and `question_type` match the blueprint.
3. Unit/module coverage matches the subject's `Syllabus.modules` distribution within tolerance.
4. No duplicate or near-duplicate questions (cosine similarity check across generated questions).
5. Every question carries valid `source_chunk_ids` when source-grounded mode is active.
6. Failed sections are regenerated individually rather than discarding the entire paper.

### 7.3 PDF Rendering Pipeline (`exports` App)

```text
Approved JSON object (QuestionPaper / GeneratedNotes / AnswerKey) saved in PostgreSQL
  → Celery render job (`exports.tasks.render_pdf`)
  → Versioned Jinja2 / Django HTML + CSS template
      - Server-side math/code formatting (KaTeX/MathML or Pygments for CSE/IT code blocks)
      - Explicit watermark/footer: "Practice Paper — AI-Generated from Study Sources (Not Official)"
  → WeasyPrint PDF rendering (ReportLab fallback for complex tabular layouts)
  → Upload to private S3/R2 bucket → Return short-lived presigned download URL
```

---

## 8. Technical Architecture & Repository Evolution

### 8.1 Target Stack (Evolving Current Repo)

| Layer | Current v1 | v2 Production Target |
|---|---|---|
| **Mobile Client (Primary)** | Legacy React + Vite prototype (`frontend/`) | **Kotlin + Jetpack Compose (Material 3)** native Android app (`android/`) with KMP-ready domain/network layer |
| **Mobile Networking & Auth** | Browser `fetch` + `localStorage` | **Ktor Client / Retrofit + OkHttp** + `kotlinx.serialization` (generated/aligned with `drf-spectacular` OpenAPI), **EncryptedSharedPreferences / Android Keystore** for JWTs + `Authenticator` auto-refresh |
| **Offline & Background (Client)** | None | **Room DB** (offline syllabus, saved notes, chat history, flashcards) + **WorkManager** (reliable PDF upload retries) + **FCM** push notifications for async jobs |
| **Mobile PDF & Sharing** | None | Native Android `PdfRenderer` / AndroidX PDF viewer + system **Share Sheet** (WhatsApp, Telegram, Print) |
| **Admin Interface** | Basic Django Admin | **Django Admin** (customized for `academics`, `ai_gateway` health, & usage dashboards—no separate React admin SPA needed) |
| **Backend** | Django 5.1 + DRF + drf-spectacular | Same modular monolith (no microservices) |
| **Database** | SQLite (dev) / Postgres 16 (Docker) | PostgreSQL 16 + `pgvector` + FTS (`tsvector`) |
| **Queue & Cache** | Redis 7 + Celery 5.4 | Same + dedicated queues (`ingestion`, `generation`, `exports`) |
| **Storage** | Local `MEDIA_ROOT` | S3-compatible private object storage (Cloudflare R2 / AWS S3) |
| **AI Layer** | Direct `google-genai` in `ai_engine/client.py` | Provider-neutral `ai_gateway` (Cloudflare Workers AI, OpenRouter, Paid Gemini, etc.) + Pydantic v2 |
| **PDF & OCR** | PyMuPDF extraction only | PyMuPDF + gated Tesseract/OCR + WeasyPrint HTML/CSS PDF renderer |
| **Observability** | Python logging | Sentry + structured JSON logs + OpenTelemetry/admin cost & latency metrics |
| **Payments** | None | Razorpay or Cashfree (after pilot validation & merchant onboarding) |

### 8.2 Target Modular Monolith Layout

Build on the existing 5 Django apps (`accounts`, `academics`, `documents`, `ai_engine`, `chat`) and add focused apps only as needed:

- **Existing (Keep & Evolve):**
  - `accounts`: add email verification, DPDP consent timestamp, age attestation, and velocity checks.
  - `academics`: add `Regulation`, normalized `Unit`/`LearningOutcome`, and validated `ExamPattern` blueprints.
  - `documents`: migrate `DocumentChunk` to `pgvector` + `ChunkEmbedding`, add S3/R2 storage backend and gated OCR.
  - `ai_engine`: retain `prompts.py` (9 exam modes & `<academic_context_data>` defense) and `retrieval.py` (upgrade to `pgvector` + RRF); extract `client.py` into `ai_gateway`.
  - `chat`: add SSE streaming endpoint and persisted citation verification.
- **New v2 Apps (Add Incrementally):**
  - `ai_gateway`: `AIProvider`, `AIModel`, `ProviderHealth`, `AIRouter`, `UsageAccount`, `UsageLedgerEntry`, `UsageReservation`.
  - `generators`: `GenerationJob`, `QuestionPaper`, `QuestionPaperItem`, `GeneratedNote`, `FlashcardSet`, Pydantic validators.
  - `exports`: `ExportJob`, versioned HTML/CSS templates, WeasyPrint renderer, presigned download tracking.
  - `billing` (Phase 5+): `Plan`, `Subscription`, `Payment`, `Invoice`.

### 8.3 High-Level v2 Data Flow

```mermaid
flowchart TD
    A[Kotlin Jetpack Compose Android App] --> B[Django REST API]
    B --> C[Auth, Academic Context & Tenant Permissions]
    C --> D[Usage Ledger & Budget Guard]
    D --> E[ai_gateway Task Router]
    E --> F[Hybrid RAG: pgvector + FTS + RRF]
    F --> G[(PostgreSQL 16 + pgvector)]
    E --> H[Provider Adapters]
    H --> I[Approved AI Providers]
    I --> H
    H --> J[Pydantic Validation & Citation Check]
    J --> K[(Validated Study Artifacts)]
    K --> L[Celery: exports PDF Job]
    L --> M[WeasyPrint HTML/CSS Renderer]
    M --> N[(Private S3 / R2 Storage)]
    N --> A
    B --> O[Redis]
    O --> P[Celery Workers]
    P --> F
    P --> H
    P --> L
    P --> Q[FCM Push Notification]
    Q --> A
```

---

## 9. Business Model, Unit Economics & Go-To-Market

### 9.1 Revenue Streams

1. **Freemium Student Plan (₹0):** Limited monthly credits to experience syllabus-grounded tutoring and 1–2 mock papers.
2. **ExamMate Plus (₹99–₹149/month or ₹399–₹599/semester):** Higher credit limits, larger PDF library, full mock exams, answer evaluation, and printable PDF exports. *(Pricing hypotheses to validate in pilot interviews.)*
3. **Department / College Pilot (₹10,000–₹25,000/year):** Shared faculty resource library, official department blueprints, and cohort analytics.
4. **Curated Exam Packs:** Optional one-time semester/subject packs using only content ExamMate is licensed to distribute.

### 9.2 Unit Economics & SLO Targets

Measure p50 and p95 cost per workflow before locking pricing:

$$\text{Cost per feature} = \text{Embedding (amortized)} + \text{OCR (if used)} + \text{Generation tokens/Neurons} + \text{Storage/Bandwidth} + \text{Worker compute}$$

Target operational SLOs for the pilot:

- **RAG Tutor Time-to-First-Token (TTFT):** $< 2.5\text{ s}$ (with SSE streaming).
- **PDF Ingestion (50-page digital PDF):** $< 30\text{ s}$ end-to-end.
- **Mock Paper + PDF Export:** $< 45\text{ s}$ async via Celery.
- **Citation Integrity:** $100\%$ of returned `source_chunk_ids` verified against retrieved chunks.

### 9.3 Go-To-Market (MAKAUT Pilot)

1. Recruit **20–50 students** from 1–2 MAKAUT CSE/IT semesters during an active internal/semester exam cycle.
2. Seed verified syllabi, permitted notes, and verified paper blueprints via `seed_makaut`.
3. Measure weekly repeat usage, citation trust, and p95 AI cost per active student.
4. Collect faculty review on 10 generated mock papers before opening paid Plus subscriptions.

---

## 10. Codebase-Grounded Upgrade Roadmap (v1 -> v2)

Instead of rebuilding from scratch, execute in vertical increments from the existing repository:

### Phase 0 — Provider Audit, Golden Eval Set & Telemetry Baseline
- Audit Cloudflare Workers AI, OpenRouter, and paid Gemini/Together terms for student/consumer eligibility and DPDP compliance.
- Expand `backend/fixtures/` into a **50–100 question MAKAUT CSE/IT golden evaluation set** with expected source pages and rubric points, integrated into `pytest`.
- Add structured logging for token/latency tracking in `ai_engine`.

### Phase 1 — `pgvector` Migration & Embedding Versioning
- Update `docker-compose.yml` to `pgvector/pgvector:pg16` and add `pgvector` to `backend/requirements.txt`.
- Introduce `ChunkEmbedding` (with `embedding_model`, `embedding_dim`, `embedding_version`) and PostgreSQL `tsvector` FTS.
- Upgrade `ai_engine/retrieval.py` to execute hybrid search + RRF in SQL (retaining `numpy` fallback only for SQLite tests).
- Add `Regulation` and normalized `Unit` support to `academics`, and configure S3/R2 private storage for `documents`.

### Phase 2 — Provider-Neutral `ai_gateway`, Usage Ledger & Kotlin App Foundation
- Refactor `backend/ai_engine/client.py` into `ai_gateway` (`BaseAIProvider`, `AIRouter`, `AIProvider`, `AIModel`, `ProviderHealth`).
- Implement `UsageAccount`, `UsageReservation` (with `idempotency_key`), and `UsageLedgerEntry` (`reserve -> settle -> refund`).
- Add Cloudflare Workers AI adapter + approved fallback route + circuit breakers.
- Add email verification, campus-safe velocity limits, and **Play Integrity API** attestation for mobile API requests.
- Bootstrap the **`android/` Kotlin + Jetpack Compose** app (JWT auth with Android Keystore, academic profile picker, PDF upload via WorkManager, SSE RAG tutor chat, and credit-balance display) against the existing `drf-spectacular` OpenAPI schema.

### Phase 3 — Structured Generation & Exam Blueprint Engine
- Define Pydantic v2 schemas for `ExamBlueprint`, `QuestionPaper`, `GeneratedNote`, `FlashcardSet`, and `AnswerEvaluation`.
- Upgrade `ai_engine/prompts.py` structured modes to output validated JSON + run deterministic mark/coverage/duplicate/citation checks.
- Build native Kotlin Compose screens for **Mock Exam Builder**, **Timed Practice**, **Offline Flashcards (Room DB)**, and **Answer Evaluation**.

### Phase 4 — Deterministic PDF Export (`exports`) & Gated OCR
- Create `exports` Django app with Celery render jobs, WeasyPrint HTML/CSS templates (with math/code formatting and AI-generated disclaimers), and presigned S3/R2 download links.
- Add credit-gated Tesseract/OCR fallback for `scanned_unsupported` PDFs.
- Wire native Android PDF viewer, **Share Sheet** export, and **FCM push notifications** for async job completion.
- Configure **Django Admin** dashboards for Usage & Provider Health.

### Phase 5 — Controlled MAKAUT Pilot & Monetization
- Distribute signed pilot APK/AAB (via Firebase App Distribution / Play Internal Testing) to 20–50 MAKAUT CSE/IT students; track p50/p95 cost per student, retrieval hit rate, and PDF export usage.
- Iterate on prompt/retrieval quality and mobile UX from real student feedback and faculty review.
- Integrate **Google Play Billing** (for in-app Play Store subscriptions) or **Razorpay/Cashfree Android SDK** (subject to Play Store policy for digital study content) (`billing` app) and launch ExamMate Plus once unit economics are proven.

---

## 11. Quality, Privacy, Security & Compliance

### 11.1 Academic Integrity & Quality
- Every grounded answer must expose verifiable `document_name` and `page_number` citations.
- Never fabricate citations, paper patterns, or university rules; return `insufficient_sources` when retrieval confidence is low.
- Clearly label all generated papers and evaluations as **AI-generated practice material, not official MAKAUT papers or guaranteed exam predictions**.

### 11.2 Privacy, Security & Indian DPDP Act Alignment
- **DPDP Act (2023) readiness:** Collect minimal personal data, display clear purpose notice naming third-party AI processors, record explicit consent, and provide self-service deletion of uploads, chats, and accounts.
- **Age & provider compliance:** Enforce age attestation / terms aligned with selected AI providers; never send private student uploads to any free tier that permits human review or model training on user data.
- **Security baseline (building on v1):** Keep HTTPS, JWT rotation/blacklisting, UUID private storage, `%PDF-` magic-header validation, `<academic_context_data>` prompt-injection isolation, and tenant-isolation `pytest` coverage; add **Google Play Integrity API** (to deter automated APK abuse), TLS certificate pinning (optional with rotation plan), malware scanning, presigned expiring URLs, secrets manager, and automated DB backups before public pilot.

---

## 12. What Not to Build Yet

To keep ExamMate focused and shippable by a small team, postpone:

- **iOS native app & full web SPA rewrite** (focus on Android Kotlin + Jetpack Compose first; keep networking/domain models KMP-ready if iOS is added post-pilot).
- Microservices (keep the Django modular monolith).
- Fine-tuning or hosting custom foundation models.
- Pan-India university scraping before MAKAUT retention is proven.
- Voice tutors, live lecture transcription, social feeds, or multi-agent swarms.
- Letting students manually pick raw AI models/providers.

---

## 13. References and Verification Links

All provider-specific facts in Section 3 were checked on 27 December 2026. Verify limits, pricing, and terms again before production launch.

1. [Cloudflare Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/) · [Limits](https://developers.cloudflare.com/workers-ai/platform/limits/) · [Models](https://developers.cloudflare.com/workers-ai/models/)
2. [OpenRouter free models](https://openrouter.ai/collections/free-models/) · [Rate limits](https://openrouter.ai/docs/api_reference/limits) · [Free Router](https://openrouter.ai/docs/cookbook/get-started/free-models-router-playground) · [Terms](https://openrouter.ai/terms/)
3. [Groq rate limits](https://console.groq.com/docs/rate-limits) · [Models](https://console.groq.com/docs/models) · [Services Agreement](https://console.groq.com/docs/legal/services-agreement)
4. [Gemini API rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) · [Pricing](https://ai.google.dev/gemini-api/docs/pricing) · [Additional Terms](https://ai.google.dev/gemini-api/docs/terms) · [Embeddings](https://ai.google.dev/gemini-api/docs/embeddings)
5. [NVIDIA NIM FAQ](https://docs.api.nvidia.com/nim/docs/product) · [Trial Terms](https://assets.ngc.nvidia.com/products/api-catalog/legal/NVIDIA%20API%20Trial%20Terms%20of%20Service.pdf)
6. [Cohere rate limits](https://docs.cohere.com/docs/rate-limits)
7. [Cerebras rate limits](https://inference-docs.cerebras.ai/support/rate-limits)
8. [Mistral usage limits](https://docs.mistral.ai/admin/billing-usage/usage-limits)
9. [Hugging Face Inference Providers pricing](https://huggingface.co/docs/inference-providers/main/pricing)
10. [SambaNova plans](https://cloud.sambanova.ai/plans)
11. [Together AI quickstart](https://docs.together.ai/docs/quickstart)
12. [Perplexity API billing](https://docs.perplexity.ai/docs/getting-started/projects)

*This is a product and engineering planning document, not legal advice. Obtain provider confirmation and appropriate legal review before opening public registration or processing real student data.*
