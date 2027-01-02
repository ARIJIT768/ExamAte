# ExamMate REST API Documentation

Interactive OpenAPI / Swagger documentation is automatically served by Django (`drf-spectacular`) when the backend is running:

- **Swagger UI**: `http://127.0.0.1:8000/api/docs/`
- **ReDoc**: `http://127.0.0.1:8000/api/redoc/`
- **OpenAPI Schema JSON/YAML**: `http://127.0.0.1:8000/api/schema/`

All protected endpoints require header: `Authorization: Bearer <access_token>`.

## Endpoints Summary

### Health
- `GET /api/health/` — Service health check.

### Authentication (`/api/auth/`)
- `POST /api/auth/register/` — Register student account + academic profile; returns JWT `access`, `refresh`, `user`.
- `POST /api/auth/login/` — Email + password login; returns JWT `access`, `refresh`, `user`.
- `POST /api/auth/refresh/` — Rotate refresh token and issue new access token.
- `POST /api/auth/logout/` — Blacklist refresh token.
- `GET /api/auth/profile/` — Get authenticated user & academic profile.
- `PATCH /api/auth/profile/` — Update profile details, course, semester, and preferred subjects.
- `POST /api/auth/change-password/` — Validate old password and set new password.
- `GET /api/auth/admin/users/` — Admin-only paginated user list.

### Academics (`/api/academics/`)
- `GET /api/academics/universities/`
- `GET /api/academics/colleges/?university=<uuid>`
- `GET /api/academics/courses/?university=<uuid>`
- `GET /api/academics/semesters/?course=<uuid>`
- `GET /api/academics/subjects/?semester=<uuid>&course=<uuid>&search=<text>`
- `GET /api/academics/exam-patterns/?university=<uuid>`

### Documents (`/api/documents/`)
- `GET /api/documents/?ownership=owned|shared&subject=<uuid>&status=<status>&search=<q>` — List accessible documents.
- `POST /api/documents/` — Upload PDF (`multipart/form-data`) and queue Celery processing.
- `GET /api/documents/shared/` — List documents shared with the authenticated student.
- `GET /api/documents/<uuid>/` — Retrieve document metadata (owner or authorized recipient).
- `DELETE /api/documents/<uuid>/` — Delete owned document and stored PDF.
- `GET /api/documents/<uuid>/download/` — Authorized private PDF download.
- `GET /api/documents/<uuid>/status/` — Check Celery extraction/embedding progress.
- `POST /api/documents/<uuid>/reprocess/` — Retry failed processing (owner only).
- `GET /api/documents/<uuid>/share/` — List shares (owner only).
- `POST /api/documents/<uuid>/share/` — Share owned document with another registered student (`{"email": "..."}`).
- `POST /api/documents/<uuid>/revoke/` — Revoke student access (`{"email": "..."}` or `{"user_id": "..."}`).

### Chat (`/api/chat/`)
- `GET /api/chat/conversations/?subject=<uuid>` — List owned conversations.
- `POST /api/chat/conversations/` — Create conversation.
- `GET /api/chat/conversations/<uuid>/` — Retrieve owned conversation.
- `PATCH /api/chat/conversations/<uuid>/` — Rename or update subject/documents.
- `DELETE /api/chat/conversations/<uuid>/` — Delete owned conversation.
- `GET /api/chat/conversations/<uuid>/messages/` — Retrieve messages and source citations.
- `POST /api/chat/conversations/<uuid>/messages/` — Submit question (`mode`: `normal`, `exam_10`, `short_2`, `short_5`, `summary`, `mcq`, `revision_notes`, `practice`, `evaluate`).

### AI Utilities (`/api/ai/`)
All AI endpoints are rate-limited (`AI_RATE_LIMIT_PER_MINUTE`, default `30/min`).
- `POST /api/ai/summarise/`
- `POST /api/ai/mcqs/`
- `POST /api/ai/revision-notes/`
- `POST /api/ai/practice-questions/`
- `POST /api/ai/exam-answer/`
- `POST /api/ai/evaluate-answer/`
