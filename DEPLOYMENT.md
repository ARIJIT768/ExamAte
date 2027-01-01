# ExamAte Production Deployment Guide (Free-Tier Stack)

This repository is pre-configured for zero-cost / free-tier cloud deployment across:
- **Render** (`backend/` Docker Web Service + `frontend/` Static Site via `render.yaml`)
- **Neon** (Free Serverless PostgreSQL + `pgvector` + S3-compatible **Neon Object Storage**, no card required)
- **Upstash** (Free Serverless Redis `rediss://`)
- **Expo EAS** (Mobile Android APK/AAB, iOS, & Over-The-Air JS/UI Updates via `expo-updates`)

---

## Step 1: Provision Free External Data Services

### 1.1 PostgreSQL + `pgvector` (Neon)
1. Create a free project in **Neon** (or **Supabase**).
2. Open the Neon SQL Editor and run:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
3. Copy your pooled connection string (`DATABASE_URL`), e.g.:
   `postgresql://user:password@ep-example.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`

### 1.2 Redis (Upstash)
1. Create a free Redis database in **Upstash**.
2. Copy the TLS Redis URL (`rediss://default:<PASSWORD>@<HOST>:6379`).
   *(Django & Celery in `backend/config/settings.py` automatically handle `rediss://` TLS settings.)*

### 1.3 Private PDF & Export Storage (Neon Object Storage — No Card Required)
Your Neon project (`aws-ap-southeast-1`) includes S3-compatible private Object Storage (`examate-private-media`), already pulled into your local `.env`:
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_STORAGE_BUCKET_NAME` (`examate-private-media`)
- `AWS_S3_ENDPOINT_URL` -> copy `AWS_ENDPOINT_URL_S3` from `.env` (`https://br-falling-breeze-bs1agn9k.storage.c-7.ap-southeast-1.aws.neon.tech`)
- `AWS_S3_REGION_NAME` -> `ap-southeast-1`

---

## Step 2: Deploy Backend & Web Frontend on Render

1. Push this repo to GitHub (`.env` and `backend/db.sqlite3` are ignored by `.gitignore`).
2. In **Render Dashboard** -> **New** -> **Blueprint**, select your GitHub repository.
   Render reads `render.yaml` automatically and creates:
   - `examate-api` (**Root Directory:** `backend`, Docker)
   - `examate-web` (**Root Directory:** `frontend`, Static Site built with `npx expo export --platform web`)
3. Fill in the prompted `sync: false` secrets for `examate-api`:
   - `DATABASE_URL` (Neon)
   - `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` (Upstash)
   - `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_ENDPOINT_URL` (Cloudflare R2)
   - `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_AI_TOKEN`, `OPENROUTER_API_KEY`, `COHERE_API_KEY`, `GEMINI_API_KEY`
4. Verify your live backend URL matches `EXPO_PUBLIC_API_BASE_URL` on `examate-web` (e.g. `https://examate-api.onrender.com/api`) and `CORS_ALLOWED_ORIGINS` on `examate-api` matches your live static site URL (e.g. `https://examate-web.onrender.com`).

> **Note on Render Free Tier Workers:** Render's free plan does not include a separate Background Worker service, so `render.yaml` defaults `CELERY_TASK_ALWAYS_EAGER="True"` (running PDF processing & PDF export inline in the API process). If you add a Render paid Worker or Railway worker later, set `CELERY_TASK_ALWAYS_EAGER="False"`.

---

## Step 3: Build the React Native Mobile App & Enable OTA Updates (Expo EAS)

1. Install EAS CLI and log in:
   ```bash
   npm install -g eas-cli
   eas login
   ```
2. Link your Expo project & configure OTA updates (populates `updates.url` & `extra.eas.projectId` in `frontend/app.json`):
   ```bash
   cd frontend
   eas init
   eas update:configure
   ```
3. Update `EXPO_PUBLIC_API_BASE_URL` in `frontend/eas.json` if your Render API hostname differs from `https://examate-api.onrender.com/api`.
4. Build an installable Android APK (`preview` channel) or Play Store bundle (`production` channel):
   ```bash
   # Direct installable Android APK
   eas build --platform android --profile preview

   # Play Store AAB
   eas build --platform android --profile production
   ```
5. Push instant Over-The-Air (OTA) JS/UI updates later without rebuilding the APK:
   ```bash
   cd frontend
   eas update --branch preview --message "UI update"
   # or for Play Store users:
   eas update --branch production --message "UI update"
   ```
