# ExamMate Deployment Guide

## Architecture Separation

For production, deploy the following separated components:
1. **Frontend**: React static build served via Nginx / Vercel / Cloudflare Pages / Netlify.
2. **Backend API**: Django + Gunicorn (`backend/Dockerfile`).
3. **Background Worker**: Celery worker (`celery -A config worker`) sharing access to private media storage or S3-compatible object storage.
4. **Database**: Managed PostgreSQL (with optional `pgvector` extension for future million-chunk scale).
5. **Broker**: Managed Redis (Upstash / Railway / Render / self-hosted Redis).
6. **Private Media Storage**: Private S3 / Cloudflare R2 / GCS bucket (replace `STORAGES["default"]` with `django-storages` S3 backend; never enable public bucket read access).
7. **AI Service**: Google Gemini API (`GEMINI_API_KEY` set only in backend & Celery worker environment variables).

## Cost-Aware Hosting Notes

- **Free / Low-Cost Options (Subject to provider limits)**:
  - Frontend static hosting: Cloudflare Pages / Vercel / Netlify free tiers (may have bandwidth or commercial-use limits).
  - Backend + Worker + Postgres + Redis: Render, Railway, or Fly.io offer starter/free tiers, though free Redis/Postgres tiers often have connection, storage, or sleep limits—paid starter plans (typically \$5–\$15/mo) are recommended for reliable always-on Celery workers.
  - Gemini API: Google AI Studio has a rate-limited free tier for `gemini-2.5-flash` and `gemini-embedding-001`, and pay-as-you-go billing for higher quotas. Never assume free tiers are unlimited or permanent.

## Required Production Environment Checklist

Set these in production `.env` / platform secrets:
- `DJANGO_DEBUG=False`
- `DJANGO_SECRET_KEY=<long-random-50+-char-secret>`
- `DJANGO_ALLOWED_HOSTS=api.yourdomain.com`
- `DATABASE_URL=postgres://user:pass@host:5432/exammate`
- `DB_SSL_REQUIRE=True`
- `REDIS_URL=rediss://...`
- `CELERY_BROKER_URL=rediss://...`
- `CELERY_RESULT_BACKEND=rediss://...`
- `GEMINI_API_KEY=<server-only-key>`
- `CORS_ALLOWED_ORIGINS=https://yourdomain.com`
- `CSRF_TRUSTED_ORIGINS=https://yourdomain.com,https://api.yourdomain.com`
- `DJANGO_SECURE_SSL_REDIRECT=True`
- `DJANGO_SESSION_COOKIE_SECURE=True`
- `DJANGO_CSRF_COOKIE_SECURE=True`

## Running with Docker Compose

```powershell
Copy-Item .env.example .env
# Edit .env with strong DJANGO_SECRET_KEY and GEMINI_API_KEY
docker compose up --build -d
```

## Database Migrations & Backups

- Run migrations during release:
  ```bash
  python manage.py migrate --noinput
  python manage.py seed_makaut
  python manage.py collectstatic --noinput
  ```
- Schedule daily `pg_dump` backups to encrypted private storage:
  ```bash
  pg_dump "$DATABASE_URL" | gzip > exammate_backup_$(date +%F).sql.gz
  ```
