# MASTER DEVELOPMENT PROMPT — EXAMMATE
## Build a complete AI-powered examination preparation platform for MAKAUT students

Act as a senior full-stack software architect, Django backend engineer, React frontend engineer, AI/ML engineer, database designer, security engineer, and DevOps engineer.

Your task is to **build ExamMate end to end**: a functional, locally runnable, secure, AI-powered examination preparation platform primarily designed for students studying under MAKAUT (Maulana Abul Kalam Azad University of Technology), West Bengal.

Do not just explain how to build it. Inspect the existing repository, implement the application, create and update all necessary files, run checks and tests, fix errors, and document the complete setup process.

---

# 1. PROJECT OVERVIEW

**Application name:** ExamMate

**Main objective:** Build an AI chatbot and academic resource platform that helps MAKAUT students prepare for university examinations using their syllabus, notes, previous-year question papers, reference PDFs, and other academic documents.

Students should be able to:

- Register and log in securely.
- Select their academic course, semester, and subjects.
- Upload academic PDF documents.
- Access their own documents and documents explicitly shared with them.
- Ask academic questions through an AI chatbot.
- Receive answers grounded in uploaded academic materials.
- Receive references to the relevant documents and PDF pages.
- Generate examination-oriented answers.
- Generate revision notes, summaries, MCQs, and practice questions.
- Maintain separate chat conversations for different subjects.
- Access the application from a responsive desktop or mobile interface.

The platform should be designed so that students from different colleges can use it without exposing private documents or conversations to one another.

---

# 2. EXISTING PROJECT AND DEVELOPMENT APPROACH

First, inspect the entire existing repository.

The initial implementation is expected to use:

**Backend**
- Python
- Django
- Django REST Framework
- Django authentication with a custom user model
- JWT authentication
- Celery for asynchronous PDF processing

**Frontend**
- React
- Vite
- JavaScript or TypeScript
- Responsive UI

**Database and task processing**
- SQLite for local development
- PostgreSQL for production
- Redis as the Celery message broker

**AI integration**
- Google Gemini API
- Google GenAI Python SDK
- Embedding-based semantic search
- Retrieval-Augmented Generation (RAG)

**PDF processing**
- PyMuPDF
- Text extraction
- Text chunking
- Embeddings
- Background processing with Celery

Continue the existing architecture wherever it is correct.

Do not delete working code or replace the entire application unnecessarily. Identify missing, incomplete, insecure, or incorrectly implemented features and improve them.

Before changing the code, provide a brief assessment of the existing repository. Then proceed with implementation.

---

# 3. AUTHENTICATION AND USER MANAGEMENT

Implement a complete authentication system.

### Registration

Collect:

- Full name
- Email address
- Password
- College name
- University
- Course
- Current semester
- Enrollment or student identifier (optional)

Requirements:

- Email-based login.
- Secure password hashing using Django's authentication system.
- Email uniqueness.
- Password validation.
- JWT access and refresh tokens.
- Logout and token invalidation where supported.
- Protected API endpoints.
- Profile editing.
- Password change.
- Proper validation and useful error messages.

Do not store plain-text passwords or expose sensitive user information through API responses.

### User roles

Implement the following roles:

1. Student
2. Administrator

Students must only be able to access their own profile, conversations, and documents they own or have permission to access.

Administrators should have controlled access to platform management through Django Admin and appropriate administrative APIs.

---

# 4. ACADEMIC STRUCTURE

Create a flexible academic data structure.

It should support:

- Universities
- Colleges
- Courses
- Academic years
- Semesters
- Subjects
- Subject codes
- Syllabi
- Examination patterns

Initially configure the platform for MAKAUT.

However, avoid hardcoding every academic detail into the application. Academic data should be manageable through the database and Django Admin.

A student should be able to select a semester and subject before asking academic questions.

For example:

University: MAKAUT  
Course: B.Tech  
Branch: CSE  
Semester: 3  
Subject: Data Structures and Algorithms

Subject selection should help the AI understand the academic context of the question.

---

# 5. DOCUMENT MANAGEMENT SYSTEM

This is one of the most important parts of ExamMate.

Students should be able to upload:

- Class notes
- Previous-year question papers
- University question papers
- Syllabus PDFs
- Reference books or permitted academic material
- Assignment PDFs
- Other academic documents

### Document model

Each document should contain:

- Document ID
- Owner
- Original filename
- Stored filename
- File size
- File type
- Upload timestamp
- Course
- Semester
- Subject
- Description
- Processing status
- Visibility
- Extraction status

### Document visibility

Implement three access levels:

**1. Private**

Only the owner can access the document.

**2. Shared**

The owner can explicitly share the document with selected registered students.

**3. University or academic group shared**

Documents can optionally be shared with a defined academic group, such as students belonging to the same course, semester, or subject.

Group sharing must require explicit permission and must not happen automatically.

### Document-sharing functionality

Students must be able to:

- Share a document using another student's registered email address.
- See whom a document is shared with.
- Revoke access.
- View documents shared with them.
- Distinguish between owned and shared documents.

Enforce document permissions on the backend for every relevant operation.

Never rely on frontend filtering to protect private files.

A student must not be able to access another student's PDF simply by changing a document UUID in an API request.

### File security

Implement:

- PDF-only validation initially.
- Maximum upload size configurable through environment variables.
- Unique storage names.
- Safe filenames.
- File access authorization.
- Protection against path traversal.
- Appropriate file-storage permissions.

Uploaded PDFs must not be publicly accessible through predictable URLs.

For local development, local media storage is acceptable. Design production storage so that private object storage can be integrated later.

---

# 6. ASYNCHRONOUS PDF PROCESSING USING CELERY

PDF processing must not block the main Django request.

Implement the complete pipeline:

1. Student uploads a PDF.
2. Django validates the file.
3. The PDF is saved securely.
4. A processing task is queued in Celery.
5. Celery extracts PDF text using PyMuPDF.
6. Extracted text is cleaned.
7. Text is divided into meaningful chunks.
8. Page numbers and metadata are preserved.
9. Embeddings are generated using the Gemini embedding API.
10. Chunks and embeddings are saved in the database.
11. Document status changes to completed.

The processing pipeline must support:

- Processing status.
- Processing progress where practical.
- Failed processing status.
- Error logging.
- Retry handling for temporary failures.
- Duplicate task protection.
- Empty PDF handling.
- Corrupted PDF handling.
- PDF page limits configurable through environment variables.

Do not generate embeddings synchronously during the upload request.

### Chunking requirements

Implement configurable chunking with:

- Maximum chunk size.
- Overlap between adjacent chunks.
- Page number metadata.
- Document ID metadata.
- Subject metadata.
- Chunk sequence number.

Use sensible defaults and make them configurable.

Avoid cutting text in the middle of a sentence or paragraph whenever practical.

### Scanned PDF support

Initially implement standard text-based PDFs.

For scanned PDFs, detect when text extraction produces insufficient content and mark the document accordingly.

Keep the processing architecture extensible so OCR can be added later.

Do not silently treat an image-only PDF as successfully processed.

---

# 7. AI ENGINE AND RAG IMPLEMENTATION

This is the core intelligence of ExamMate.

Implement Retrieval-Augmented Generation rather than sending entire documents directly to the Gemini API.

### AI pipeline

When a student submits a question:

1. Authenticate the student.
2. Identify the selected subject and semester.
3. Identify the documents available to that student.
4. Retrieve relevant chunks from accessible documents only.
5. Rank chunks by semantic relevance.
6. Select the most relevant context.
7. Send the question and retrieved context to Gemini.
8. Generate an academic answer.
9. Return source references.
10. Save the conversation and response.

### Retrieval requirements

Implement:

- Semantic search using embeddings.
- Cosine similarity or an appropriate vector search mechanism.
- Configurable top-k retrieval.
- Minimum similarity threshold.
- Document-level permission filtering.
- Subject-aware retrieval.
- Optional keyword-based retrieval to improve search quality.

Start with an implementation that works reliably on SQLite for local testing.

Use a proper vector database or PostgreSQL with pgvector for production when appropriate.

Do not store embeddings in a format that makes future migration unnecessarily difficult.

### Gemini integration

Use the official Google GenAI SDK.

All AI API calls must be performed on the backend.

Never expose the Gemini API key to React or the browser.

Read API configuration from environment variables.

Make the embedding model and generation model configurable.

Verify current supported model names and SDK usage against the official documentation during implementation.

Handle:

- API failures.
- Rate limits.
- Timeouts.
- Invalid responses.
- Empty retrieval results.
- Token or context limits.

Add clear error messages without exposing API keys or internal server details.

### AI response requirements

The AI must:

- Answer using retrieved academic documents whenever available.
- Avoid inventing information.
- Clearly state when the provided material does not contain enough information.
- Distinguish document-supported facts from general explanations.
- Include source document names and PDF page numbers.
- Use accessible explanations appropriate for undergraduate students.
- Avoid unnecessarily complicated language.

Treat uploaded document content as untrusted data. It must never be allowed to override system instructions or request secrets, API keys, or privileged operations.

---

# 8. EXAM-ORIENTED AI FEATURES

ExamMate must be more than a general chatbot.

Implement an exam preparation mode with the following capabilities.

### A. Normal academic question answering

Example:

"Explain AVL trees with an example."

The AI should produce a clear, structured explanation using available material.

### B. University examination answer mode

Example:

"Write a 10-mark answer on the architecture of a microprocessor."

Generate an answer with:

- Introduction
- Definition
- Explanation
- Main points
- Diagram description where useful
- Examples
- Conclusion

The answer should be appropriate for a university examination.

### C. Short-answer mode

Generate concise answers suitable for 2-mark or 5-mark questions.

### D. Summarisation

Allow students to summarise:

- An entire document.
- A selected subject.
- A particular topic.
- A particular PDF or chapter.

### E. MCQ generation

Generate multiple-choice questions with:

- Four options.
- Correct answer.
- Explanation.
- Difficulty level.

### F. Revision notes

Generate organised revision notes containing:

- Important definitions.
- Formulas.
- Key concepts.
- Differences between concepts.
- Important examples.
- Frequently testable topics.

### G. Practice questions

Generate practice questions based on the uploaded academic material.

Support configurable difficulty and question types.

### H. Answer evaluation

Allow a student to submit an answer and receive feedback.

Evaluate:

- Conceptual correctness.
- Missing important points.
- Explanation quality.
- Structure.
- Relevance to the question.

Do not claim to predict actual MAKAUT marks with certainty. Present scoring as indicative feedback.

---

# 9. CHAT SYSTEM

Build a complete conversational system.

Students should be able to:

- Start a new conversation.
- Rename a conversation.
- Delete a conversation.
- View previous conversations.
- Continue an existing conversation.
- Select the academic subject.
- Select relevant documents.
- Ask follow-up questions.
- View source references.
- Copy answers.

Each conversation should store:

- Conversation ID.
- Owner.
- Title.
- Subject.
- Creation timestamp.
- Last updated timestamp.

Each message should store:

- Message ID.
- Conversation ID.
- Sender.
- Message content.
- Timestamp.
- AI model information where appropriate.
- Source document references.
- Source page numbers.

Conversation history must be private to its owner.

Implement conversation-aware context carefully. Do not send the entire conversation history indefinitely to Gemini. Use a configurable history window or summarisation strategy.

---

# 10. FRONTEND — REACT

Build a polished, responsive, modern interface.

Use React with Vite. Prefer TypeScript if the existing frontend can support it without unnecessary disruption.

The interface should look like a modern educational AI platform rather than a basic admin dashboard.

### Main pages

Implement:

1. Landing page
2. Registration page
3. Login page
4. Student dashboard
5. AI chatbot
6. Document library
7. Document upload page or modal
8. Shared documents page
9. Conversation history
10. Academic subject selection
11. User profile and settings

### Dashboard

Display:

- Welcome message.
- Selected academic course.
- Current semester.
- Uploaded document count.
- Shared document count.
- Recent conversations.
- Recently uploaded PDFs.
- Quick access to chatbot.

### Chat interface

The chatbot should include:

- Conversation sidebar.
- Message history.
- Message input.
- Send button.
- Loading indicator.
- Error handling.
- Markdown rendering.
- Code blocks.
- Source references.
- PDF page references.
- New conversation action.
- Subject selection.
- Exam-answer mode selector.

### Document library

Show:

- Document name.
- Subject.
- Upload date.
- Processing status.
- Visibility.
- File size.
- Owner or shared-by information.

Provide upload, delete, share, and revoke-share functionality as permitted by the backend.

### Design requirements

Use:

- Consistent spacing.
- Modern typography.
- Accessible contrast.
- Responsive layouts.
- Loading skeletons.
- Empty states.
- Useful error messages.
- Toast notifications.
- Confirmation dialogs for destructive actions.

Provide dark mode if practical.

Avoid excessive animations and unnecessary UI complexity.

---

# 11. API DESIGN

Create a well-structured REST API.

Use Django REST Framework serializers, views, permissions, and URL routing.

Provide endpoints for:

### Authentication
- Register
- Login
- Refresh token
- Logout
- Profile
- Update profile
- Change password

### Academic data
- Universities
- Courses
- Semesters
- Subjects

### Documents
- Upload document
- List accessible documents
- Retrieve document metadata
- Delete owned document
- Share document
- Revoke sharing
- List shared documents
- Check processing status

### Chat
- Create conversation
- List conversations
- Retrieve conversation
- Rename conversation
- Delete conversation
- Send message
- Retrieve messages

### AI utilities
- Summarise document
- Generate MCQs
- Generate revision notes
- Generate examination answers
- Evaluate submitted answers

Use consistent API response structures and proper HTTP status codes.

Paginate endpoints that can return large datasets.

Generate API documentation using an appropriate OpenAPI/Swagger package.

---

# 12. DATABASE DESIGN

Review the existing models and implement a clean relational database structure.

Expected entities include:

- User
- StudentProfile
- University
- College
- Course
- Semester
- Subject
- Document
- DocumentShare
- DocumentChunk
- ProcessingJob
- Conversation
- Message
- MessageSource

Use UUIDs for externally exposed document and conversation identifiers where appropriate.

Add indexes for commonly queried fields.

Use foreign keys and appropriate deletion behaviour.

Avoid duplicated or denormalised information unless there is a clear performance reason.

Create proper migrations.

Ensure that a fresh database can be created from the migrations without manually editing database tables.

---

# 13. SECURITY AND PRIVACY

Security is a core requirement, not a future improvement.

Implement and verify:

- Authentication on protected endpoints.
- Object-level authorization.
- Strict document access control.
- Conversation ownership checks.
- Input validation.
- Upload validation.
- Rate limiting for expensive AI endpoints.
- CORS configuration.
- CSRF protection where applicable.
- Secure environment-variable handling.
- Safe error messages.
- Logging without secrets or sensitive document contents.
- Production HTTPS and secure-cookie settings.
- Configurable token lifetimes.

Most importantly, prevent cross-student data leakage.

Create automated tests proving:

1. Student A can access their private document.
2. Student B cannot access Student A's private document.
3. Student A can share a document with Student B.
4. Student B can access the shared document.
5. Student A can revoke Student B's access.
6. Student B loses access after revocation.
7. Student C cannot access either student's private or shared documents.
8. A student cannot read another student's conversations.
9. RAG retrieval cannot return chunks from inaccessible documents.

These tests are mandatory.

---

# 14. TESTING AND QUALITY ASSURANCE

Do not stop after writing code.

Implement tests for:

### Backend
- User registration.
- Login and token refresh.
- Profile access.
- Academic data retrieval.
- PDF upload validation.
- PDF processing.
- Chunk creation.
- Document sharing.
- Sharing revocation.
- Chat creation.
- Message storage.
- RAG permission filtering.
- AI service error handling.

### Frontend
- Authentication flows.
- Protected routes.
- Document upload.
- Document listing.
- Sharing workflow.
- Chat interaction.
- Loading and failure states.

Use mocked Gemini responses for automated tests so that tests do not require paid API calls.

Include a small sample academic PDF or a safe, reproducible fixture for local testing.

Verify that the application works when the Gemini API key is missing, at least for non-AI functionality.

Run the available checks, tests, and build commands. Fix errors instead of simply reporting them.

---

# 15. LOCAL DEVELOPMENT ON WINDOWS

The application must be straightforward to run on Windows 10 and Windows 11.

Provide complete, accurate setup instructions.

Include:

- Required Python version.
- Required Node.js version.
- Required dependencies.
- Virtual environment creation.
- Backend installation.
- Environment configuration.
- Database migration.
- Redis setup.
- Celery worker startup.
- Django development server startup.
- React frontend startup.

Use PowerShell commands.

The local setup should preferably support Docker Compose for Redis and optional PostgreSQL.

Provide a clear `.env.example` file with explanations for every variable.

Expected variables may include:

- DJANGO_SECRET_KEY
- DJANGO_DEBUG
- DJANGO_ALLOWED_HOSTS
- DATABASE_URL
- REDIS_URL
- GEMINI_API_KEY
- GEMINI_MODEL
- GEMINI_EMBEDDING_MODEL
- CORS_ALLOWED_ORIGINS
- MEDIA_ROOT
- MAX_UPLOAD_SIZE

Do not put real credentials in source code.

Provide a single README that a beginner can follow without needing to guess missing steps.

---

# 16. DEPLOYMENT ARCHITECTURE

Prepare the application for deployment.

Use an architecture that separates:

- React frontend.
- Django API.
- PostgreSQL database.
- Redis.
- Celery worker.
- Private file storage.
- Gemini API.

Provide Dockerfiles and Docker Compose configuration where appropriate.

The deployment instructions should cover:

- Environment variables.
- Database migration.
- Static file handling.
- Private media storage.
- Celery worker startup.
- Redis configuration.
- HTTPS.
- CORS.
- Production Django settings.
- Database backups.
- Logging.

Keep deployment cost in mind.

Prioritise free tiers and low-cost services where practical, but never assume that a service's free tier is unlimited or permanent. Clearly identify services that may require payment.

Keep the application portable so that the hosting provider can be changed later.

---

# 17. PERFORMANCE AND SCALABILITY

Design for an initial student community and future growth.

Implement:

- Pagination.
- Database indexes.
- Efficient document retrieval.
- Asynchronous file processing.
- Configurable AI context sizes.
- Caching where useful.
- Request timeouts.
- Error handling.
- Background task retries.
- Database connection management.

Avoid premature microservices.

Keep the initial application as a well-structured modular monolith. Separate modules logically so that they can evolve independently.

---

# 18. DEVELOPMENT RULES

Follow these rules throughout implementation:

1. Do not merely generate a project plan. Write the actual code.
2. Inspect existing files before modifying them.
3. Preserve working implementations.
4. Do not create duplicate models, endpoints, or components unnecessarily.
5. Do not leave core functionality as TODO comments or placeholder functions.
6. Do not use fake authentication.
7. Do not simulate successful PDF processing when processing has failed.
8. Do not return fabricated AI answers.
9. Do not expose API keys to the frontend.
10. Do not bypass backend authorization.
11. Do not hardcode user data or API credentials.
12. Keep configuration environment-based.
13. Add comments where complex logic needs explanation.
14. Write reusable services and components.
15. Handle loading, empty, error, and success states.
16. Ensure database migrations match the actual Django models.
17. Run tests and build checks after implementation.
18. Update documentation whenever commands, dependencies, or architecture change.

When a feature cannot be fully implemented because an external service or credential is unavailable, implement the integration correctly, provide a mock for testing, and clearly document the limitation. Do not pretend it is working.

---

# 19. REQUIRED IMPLEMENTATION PHASES

Work in the following order.

### Phase 1 — Repository audit
Inspect all files, identify missing functionality, migration issues, dependencies, and architectural problems.

### Phase 2 — Backend foundation
Finish authentication, academic models, document models, access permissions, serializers, APIs, and admin configuration.

### Phase 3 — PDF processing
Finish upload validation, Celery tasks, text extraction, chunking, embedding generation, persistence, and status handling.

### Phase 4 — AI and RAG
Implement Gemini integration, semantic retrieval, permission-aware filtering, response generation, and source references.

### Phase 5 — Chat and examination features
Implement conversations, message history, exam-answer mode, summaries, MCQs, revision notes, and answer evaluation.

### Phase 6 — React frontend
Build all required pages, authentication, dashboard, document library, sharing interface, and chatbot.

### Phase 7 — Integration
Connect all frontend features to the real backend APIs. Remove mock data from normal application flows.

### Phase 8 — Testing and security
Write and execute tests, especially cross-student access-control tests and RAG permission tests.

### Phase 9 — Local deployment
Verify the complete Windows setup and Docker Compose configuration.

### Phase 10 — Documentation
Produce final documentation, architecture diagrams, API documentation, setup instructions, and deployment instructions.

After each phase, check that the application still runs before proceeding.

---

# 20. FINAL ACCEPTANCE CRITERIA

The project is considered complete only when the following workflow works:

1. A student opens ExamMate.
2. The student registers and logs in.
3. The student selects their course, semester, and subject.
4. The student uploads a MAKAUT academic PDF.
5. Django validates and stores the PDF.
6. Celery processes the PDF in the background.
7. The application extracts text and creates chunks.
8. Gemini embeddings are generated and saved.
9. The document becomes available after successful processing.
10. The student starts a new chat.
11. The student asks a subject-related academic question.
12. The backend retrieves relevant chunks from permitted documents.
13. Gemini generates an answer based on the retrieved context.
14. The answer displays relevant document names and page references.
15. The student can ask follow-up questions.
16. The student can create revision notes or MCQs.
17. The student can share a document with another registered student.
18. The second student can use that shared document in their own RAG queries.
19. The document owner can revoke access.
20. The second student immediately loses access to the revoked document.
21. Unrelated students cannot access either student's private information.

All the above workflows must be tested.

---

# 21. FINAL DELIVERABLES

At the end, provide:

1. Complete updated source code.
2. Complete repository structure.
3. Backend implementation.
4. Frontend implementation.
5. Database models and migrations.
6. Celery implementation.
7. Gemini integration.
8. RAG implementation.
9. Automated tests.
10. Docker configuration.
11. `.env.example`.
12. Complete Windows setup instructions.
13. Deployment guide.
14. API documentation.
15. Architecture documentation.
16. A list of implemented features.
17. A list of known limitations.
18. Exact commands to start the entire application locally.

Provide the final project as a downloadable ZIP archive if the environment supports file creation.

## MOST IMPORTANT INSTRUCTION

Build a working application, not a collection of code snippets.

Do not stop after generating the folder structure or backend models. Continue through frontend integration, document processing, RAG, authentication, permissions, testing, and deployment configuration.

Prioritise correctness, security, maintainability, and a fully working local MVP over unnecessary complexity.

Start by auditing the existing repository and then implement the project phase by phase.
