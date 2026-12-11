# SAATHI AI – Production & Deployment Guide

> **Important:** Do not deploy to live cloud services without explicit review of secrets and service tier limits. All core features work locally on SQLite as well as in production on PostgreSQL.

---

## Architecture Overview
- **Frontend:** React + Vite deployed on **Vercel** (`frontend/vercel.json` handles SPA routing).
- **Backend:** FastAPI + Uvicorn + APScheduler deployed on **Render** (`render.yaml` included).
- **Database:** **PostgreSQL** (`psycopg[binary]`) managed via **Alembic** migrations (`backend/alembic/`).

---

## 1. Database & Alembic Migrations

`backend/app/database.py` automatically normalizes `postgres://` and `postgresql://` connection strings to `postgresql+psycopg://` for `psycopg` v3 and enables `pool_pre_ping=True`.

Run migrations against your target database:
```powershell
$env:DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/saathi_ai"
.\.venv\Scripts\alembic.exe -c backend/alembic.ini upgrade head
```

---

## 2. Backend Deployment (Render)

1. Push the repository to GitHub (never commit `.env` or `*.db` files).
2. Create a new **Blueprint** or **Web Service + PostgreSQL** on Render using `render.yaml`:
   - **Build Command:** `pip install -r backend/requirements.txt`
   - **Start Command:** `alembic -c backend/alembic.ini upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/api/health`
3. Set environment variables in Render Dashboard:
   - `ENVIRONMENT=production`
   - `DATABASE_URL` (linked from Render PostgreSQL)
   - `SECRET_KEY` (32+ random characters)
   - `GEMINI_API_KEY` (from Google AI Studio)
   - `GEMINI_MODEL=auto`
   - `FRONTEND_URL=https://your-app.vercel.app`
   - `RATE_LIMIT_ENABLED=true`
   - `ENABLE_LOCAL_WHISPER=false` (see Whisper Hosting Note below)

---

## 3. Frontend Deployment (Vercel)

1. Import the repository in Vercel and set **Root Directory** to `frontend`.
2. Framework Preset: **Vite** (`npm run build`, output directory `dist`).
3. Set Environment Variable:
   - `VITE_API_URL=https://your-saathi-backend.onrender.com/api`
4. Vercel provides automatic **HTTPS**, which is required by modern browsers for `navigator.mediaDevices.getUserMedia` microphone access.

---

## 4. Whisper Small Hosting & RAM Considerations

- **Local Laptop (i7-1355U, 16 GB RAM):** `faster-whisper` (`small`, `cpu`, `int8`) uses ~460 MB for `model.bin` weights on disk plus runtime memory for CTranslate2 INT8 tensors and FastAPI/Python, running comfortably inside 16 GB RAM with `VoiceAgent`'s singleton loader and `BoundedSemaphore(1)` concurrency guard.
- **Free Cloud Hosting (e.g., Render Free Web Service = 512 MB RAM):** 512 MB RAM is **insufficient** to reliably download, load, and run Whisper Small alongside Python/FastAPI/SQLAlchemy.
- **Recommended Deployment Options:**
  1. **Low-RAM / Free Tier:** Set `ENABLE_LOCAL_WHISPER=false`. The API returns a clean message directing users to text chat (which remains 100% functional along with browser Web Speech TTS).
  2. **Full Voice in Cloud:** Upgrade the backend instance to **2 GB+ RAM** (e.g., Render Standard) and set `ENABLE_LOCAL_WHISPER=true`, **or** offload `POST /api/voice/transcribe` to a dedicated CPU worker / Hugging Face Inference endpoint while keeping the main API lightweight.

---

## 5. APScheduler Across Restarts

- Reminders and safety check-ins are persisted in SQLite/PostgreSQL (`reminders` and `safety_checkins` tables).
- On every FastAPI startup (`lifespan`), `scheduler_service.start_scheduler()` queries all uncompleted/unnotified reminders and pending safety check-ins from the database and re-registers their APScheduler jobs automatically.
- For multi-worker production scaling, run a single Uvicorn worker (`--workers 1`) or move APScheduler to a dedicated background worker process to prevent duplicate job firing.
