# ExamMate — AI-Powered Examination Preparation Platform for MAKAUT Students

ExamMate is a full-stack academic AI study assistant and document platform built with **Django REST Framework**, **Celery + Redis**, **PyMuPDF**, **Google Gemini API (`google-genai`)**, and **React + TypeScript + Vite**. It is configured out of the box for **MAKAUT (Maulana Abul Kalam Azad University of Technology)** courses and exam formats while keeping all academic structures database-driven.

---

## Implemented Features

- **Authentication & Role Management (`accounts`)**
  - Email-based registration (full name, email, password, university, college, course, semester, optional enrollment ID)
  - JWT access & refresh token rotation + logout token blacklisting
  - Profile editing, subject selection, password change, and Student / Administrator roles
- **Dynamic Academic Structure (`academics`)**
  - Universities, Colleges, Academic Years, Courses, Semesters, Subjects, Syllabi, and Exam Patterns manageable via Django Admin
  - Pre-seeded MAKAUT B.Tech (CSE/IT/ECE), BCA, Semesters 1–8, core subjects, and 70+30 exam pattern via `python manage.py seed_makaut`
- **Secure Document Management (`documents`)**
  - Private PDF upload validation (`.pdf` extension, `%PDF-` magic header, configurable `MAX_UPLOAD_SIZE` & `MAX_PDF_PAGES`)
  - UUID-based private storage paths (no predictable public URLs, path-traversal protected downloads)
  - Three visibility levels: `private`, `shared` (per-student email invitation + instant revocation), and explicitly approved `group` sharing
- **Asynchronous PDF Processing (`documents/tasks.py`)**
  - Non-blocking Celery background extraction using PyMuPDF
  - Automatic detection of scanned/image-only, empty, and corrupted PDFs
  - Sentence/paragraph-aware overlapping chunking preserving page numbers & subject metadata
  - Batch Gemini embedding generation (`gemini-embedding-001`) with retry & duplicate-task protection
- **RAG & Exam Preparation AI Engine (`ai_engine`, `chat`)**
  - Permission-filtered semantic + keyword hybrid search (never leaks chunks from private or revoked documents)
  - Untrusted-context prompt-injection isolation (`<academic_context_data>`)
  - 9 study & exam modes: Academic Q&A, **10-Mark University Exam Answer**, **5-Mark Short Note**, **2-Mark Brief**, **Summarisation**, **MCQ Generator**, **Revision Notes**, **Practice Questions**, and **Indicative Answer Evaluation**
  - Persistent subject-wise chat conversations with bounded history window and source/page citations
- **Modern Responsive Frontend (`frontend`)**
  - Landing page, Login, Register, Dashboard, AI Study Chat, Document Library, Shared With Me, Conversation History, Subjects & Syllabus, Profile & Settings, Light/Dark mode

---

## Repository Structure

```text
ExamMate/
├── .env.example              # Environment variable template
├── .gitignore
├── docker-compose.yml        # Postgres, Redis, Django API, Celery worker, Nginx/React
├── README.md
├── docs/
│   ├── architecture.md       # System & security architecture
│   ├── api.md                # REST API reference
│   └── deployment.md         # Production & cost-aware deployment guide
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── manage.py
│   ├── pytest.ini
│   ├── config/               # Django settings, URLs, Celery app
│   ├── accounts/             # Custom email User, StudentProfile, JWT auth
│   ├── academics/            # MAKAUT hierarchy + seed_makaut command
│   ├── documents/            # PDF validation, permissions, PyMuPDF + Celery pipeline
│   ├── ai_engine/            # Google GenAI SDK client, hybrid RAG, exam prompts
│   ├── chat/                 # Conversations, messages, source citations
│   ├── fixtures/             # Reproducible MAKAUT sample PDF generator
│   └── tests/                # Auth, academics, PDF, AI, and 9 mandatory isolation tests
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── components/       # Layout, modals, Markdown renderer, dialogs, toasts
        ├── context/          # Auth, Theme, Toast providers
        ├── lib/api.ts        # JWT-aware REST client with refresh retry
        ├── pages/            # All 11 application pages
        └── tests/            # Vitest + React Testing Library specs
```

---

## Prerequisites (Windows 10 / Windows 11)

- **Python**: `3.11+` (tested on `3.11.9`)
- **Node.js**: `20+` (tested on `24.16.0`) and `npm`
- **Redis**: Required for Celery background PDF processing (easiest via Docker Desktop or Memurai/WSL2 Redis; for quick non-Redis local testing you can set `CELERY_TASK_ALWAYS_EAGER=True` in `.env`)
- **Google Gemini API Key**: Optional for running UI/auth/document management; required for embeddings & AI chat responses (get one at Google AI Studio).

---

## Local Setup Instructions (Windows PowerShell)

### 1. Configure Environment Variables

From the project root (`ExamMate/`):

```powershell
Copy-Item .env.example .env
```

Open `.env` and set `GEMINI_API_KEY=<your-google-ai-studio-key>` (keep `DJANGO_DEBUG=True` and `DATABASE_URL=sqlite:///db.sqlite3` for local development).

> **No local Redis installed?** Either start Redis with Docker:
> ```powershell
> docker compose up -d redis
> ```
> Or set `CELERY_TASK_ALWAYS_EAGER=True` in `.env` to run PDF tasks synchronously without a separate Celery/Redis process during quick local testing.

### 2. Backend Setup (PowerShell)

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r backend\requirements.txt

cd backend
python manage.py migrate
python manage.py seed_makaut
python manage.py collectstatic --noinput
```

*(Optional)* Create an administrator account for Django Admin (`/admin/`):

```powershell
python manage.py createsuperuser
```

### 3. Frontend Setup (PowerShell)

Open a new PowerShell terminal in `ExamMate\frontend`:

```powershell
cd frontend
npm install
```

---

## Exact Commands to Start ExamMate Locally

Run these in separate PowerShell windows from `ExamMate\`:

1. **Start Redis** (if using Docker):
   ```powershell
   docker compose up -d redis
   ```
2. **Start Celery Worker** (Windows requires `--pool=solo`):
   ```powershell
   cd backend
   .\.venv\Scripts\Activate.ps1
   celery -A config worker --pool=solo --loglevel=info
   ```
3. **Start Django Backend Server**:
   ```powershell
   cd backend
   .\.venv\Scripts\Activate.ps1
   python manage.py runserver 127.0.0.1:8000
   ```
4. **Start React Frontend (Vite)**:
   ```powershell
   cd frontend
   npm run dev
   ```

Open the application at:
- **Frontend App**: `http://localhost:5173`
- **Swagger API Docs**: `http://127.0.0.1:8000/api/docs/`
- **Django Admin**: `http://127.0.0.1:8000/admin/`

### Alternative: Full Stack via Docker Compose

```powershell
Copy-Item .env.example .env
# Add your GEMINI_API_KEY in .env
docker compose up --build
```

Then open `http://localhost:3000`.

---

## Running Automated Tests

### Backend Tests (`pytest`)

```powershell
cd backend
.\.venv\Scripts\pytest.exe
```

### Frontend Tests (`vitest`) and Production Build

```powershell
cd frontend
npm test
npm run build
```

---

## Known Limitations

1. **Scanned / Image-Only PDFs**: ExamMate detects image-only PDFs and marks them `scanned_unsupported` rather than silently succeeding; OCR (e.g., Tesseract / Vision OCR) is not yet enabled out of the box.
2. **SQLite Vector Search**: Local development uses in-memory cosine similarity via `numpy` over JSON-stored embeddings in SQLite. For large multi-thousand-document deployments, migrate `DocumentChunk.embedding` to PostgreSQL with `pgvector`.
3. **Gemini API Dependency**: AI chat, exam tools, and embedding generation require a valid `GEMINI_API_KEY` and network access to Google Gemini APIs. Non-AI features (auth, academics, upload validation, sharing, conversation history) operate normally without a key.
4. **Answer Evaluation**: Evaluation scores are indicative feedback only and do not guarantee official MAKAUT examination marks.

---

## Additional Documentation

- [Architecture Documentation](docs/architecture.md)
- [API Reference](docs/api.md)
- [Deployment Guide](docs/deployment.md)
