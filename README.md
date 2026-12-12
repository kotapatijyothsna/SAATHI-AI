# SAATHI AI – Your Everyday Life & Safety Companion

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?style=flat&logo=vercel)](https://saathi-ai-ecru.vercel.app)
[![Backend API](https://img.shields.io/badge/Backend%20API-Render-46E3B7?style=flat&logo=render&logoColor=000)](https://saathi-ai-backend-ifki.onrender.com/docs)
[![React](https://img.shields.io/badge/Frontend-React%2018%20%2B%20Vite%205-61DAFB?style=flat&logo=react&logoColor=000)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat&logo=fastapi&logoColor=fff)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%20%2F%20SQLite-4169E1?style=flat&logo=postgresql&logoColor=fff)](https://www.postgresql.org/)
[![Google Gemini](https://img.shields.io/badge/AI-Google%20Gemini%20API-4285F4?style=flat&logo=google&logoColor=fff)](https://ai.google.dev/)

**SAATHI AI** (*"Because everyone deserves a safer, smarter, and more independent life"*) is a full-stack, multi-agent AI life companion built for elderly individuals living independently, women, students away from home, and busy households. It combines bilingual conversational AI (English and Telugu) with structured database-backed tracking for medications, daily routines, reminders, household tasks, universal care journeys, family coordination, and consent-based safety check-ins with SOS test mode.

- **Live Web App:** https://saathi-ai-ecru.vercel.app
- **GitHub Repository:** https://github.com/kotapatijyothsna/SAATHI-AI
- **Backend API Docs (Swagger):** https://saathi-ai-backend-ifki.onrender.com/docs

---

## Table of Contents

- [Project Overview](#project-overview)
- [Problem Statement](#problem-statement)
- [Our Solution](#our-solution)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Live Demo](#live-demo)
- [Installation and Local Setup](#installation-and-local-setup)
- [Environment Variables](#environment-variables)
- [API Documentation](#api-documentation)
- [Database Design](#database-design)
- [Testing](#testing)
- [Deployment](#deployment)
- [Security and Privacy](#security-and-privacy)
- [Current Limitations and Future Enhancements](#current-limitations-and-future-enhancements)
- [Contributing](#contributing)
- [License](#license)
- [Acknowledgements](#acknowledgements)

---

## Project Overview

People living independently often juggle fragmented tools: one app for alarms, paper notes for medicines, messaging apps for family check-ins, and separate checklists for groceries or doctor appointments. **SAATHI AI** unifies everyday organization, non-diagnostic medication and routine tracking, structured care planning, and consent-based safety workflows behind one accessible interface and a multi-agent AI orchestrator powered by the Google Gemini API.

Unlike simple chatbot wrappers, SAATHI AI separates **AI reasoning (`agents/`)** from **deterministic persistence and authorization (`backend/`)**. Every write action proposed by an AI agent can be reviewed and confirmed by the user before saving to PostgreSQL/SQLite, and every safety feature enforces explicit user consent.

---

## Problem Statement

Independent living introduces practical daily challenges across several groups:

- **Elderly Individuals:** Managing multi-step medication schedules, keeping daily hydration and movement routines consistent, preparing for hospital visits, and staying connected with family without complex user interfaces.
- **Women & Individuals Living Alone:** Needing a reliable safety check-in mechanism and quick SOS help workflow with trusted contacts when feeling unsafe or unwell, without false-alarm chaos.
- **Patients & Caregivers:** Tracking follow-up appointments, lab prep, recovery milestones, and sharing responsibilities across family members transparently without losing accountability.
- **Accessibility & Language Barriers:** Many digital assistants lack bilingual support (such as English and Telugu), adjustable typography, high-contrast modes, or simplified layouts for low-literacy or elderly users.

---

## Our Solution

SAATHI AI addresses these challenges with an integrated, safety-first companion platform:

1. **Multi-Agent AI Companion (`MainAgent` + `AgentOrchestrator` + 7 Specialists):** Understands natural-language English and Telugu requests, routes general questions directly to Gemini for low-latency streaming, and delegates structured tasks (reminders, routines, household lists, social events, wellbeing habits, safety check-ins) to domain specialists with repeat-before-save confirmation.
2. **Deterministic Backend Guardrails:** All authentication, role-based family permissions, medication adherence records, APScheduler reminders, and SOS state transitions are enforced deterministically in FastAPI and SQLAlchemy—never left to LLM guesswork.
3. **Accessibility-First UI:** Built-in English/Telugu toggle, font scaling (`Normal`, `Large`, `Extra Large`), High Contrast mode, Easy Mode (streamlined navigation), Simple Guide mode, live speech captions, and Web Audio alert chimes.

---

## Key Features

### Implemented Features

- **Gemini-Powered AI Companion (`/chat`):** Real-time Server-Sent Events (SSE) streaming responses, conversation history persistence, bilingual English & Telugu support, and interactive action confirmation/editing before saving database records.
- **Universal AI Care Journeys (`/journeys`):** End-to-end care plans across 7 seeded categories (`Medical Care`, `Medication Care`, `Mental Wellness`, `Daily Living Care`, `Elderly Care`, `Personal Care`, `Caregiver Support`) plus custom categories, Gemini-generated structured task plans (with explicit Demo Mode starter templates when Gemini is unconfigured), progress snapshots, mood/energy check-ins, and automatic reminder linking.
- **Care Journey Visit & Refill Orchestrator (`/tasks` & `/api/journeys`):** Step-by-step appointment and medicine-refill coordination with dependency tracking, fair-distribution family workload scoring, offer expiry reallocation, reschedule change proposals, and transparent simulated transport/service catalogs.
- **Medication Notes & Reminders (`/medications`):** User-entered medicine schedules, tablet counts, dosage instructions, adherence completion tracking, and reminder history with explicit non-diagnostic safety notices.
- **Daily Routines & Smart Reminders (`/routines`, `/reminders`):** Morning, evening, and daily routine tracking with completion progress bars, plus one-time and recurring (`hourly`, `daily`, `weekly`) reminders persisted across restarts via APScheduler.
- **Household & Social Connections (`/household`, `/social`):** Shopping list management, chores/bills tracking, family birthday/call reminders, and social events with 1-day-before and event-time scheduled reminders.
- **Safety Center, Trusted Contacts & SOS Test Mode (`/safety`, `/contacts`):** Scheduled safety check-ins with grace periods, per-contact notification consent (`notify_consent`), escalation ordering, GPS coordinate capture with Google Maps links, SOS confirmation modal with Test/Practice Mode, alert cancellation, acknowledgement, false-alarm reporting, and per-contact delivery status logs.
- **Family Circle & Granular Permissions (`/family`):** Invite-code onboarding, scoped caregiver permissions (`reminders`, `medications`, `checkins`, `location`, `tasks`, `summaries` × `view`, `approve`, `coordinate`, `emergency_contact`), consented daily/weekly summaries, family notes/corrections, and immutable audit logs.
- **Voice Assistant (`/voice`):** Dedicated English/Telugu voice interface using browser Web Speech API (`SpeechRecognition` & `speechSynthesis`) and optional server-side `faster-whisper` audio transcription (`ENABLE_LOCAL_WHISPER=true` on 2 GB+ servers; disabled on 512 MB free cloud tiers).
- **Authentication & Accessibility (`/login`, `/register`, `/settings`):** Argon2 password hashing, JWT Bearer authentication, per-user data isolation, and persisted accessibility & notification preferences.

### Planned / Conditionally Configured Features

- **Email Notifications (Requires Provider Credentials):** Real email delivery for SOS alerts, reminders, and routine notifications is implemented in `EmailService` via SMTP (e.g., Gmail App Password) or Resend API, and activates only when valid credentials are configured in backend environment variables (currently `email_configured: false` on the live Render instance).
- **Planned Future Enhancements:** Real emergency service calling, SMS/WhatsApp alert channels, external hospital/clinic integrations, offline-first sync, and dedicated cloud speech workers (not currently active).

---

## System Architecture

SAATHI AI uses a decoupled three-layer architecture where the React SPA communicates with a FastAPI backend that runs the multi-agent orchestration layer in-process and persists state to PostgreSQL (or SQLite locally).

```mermaid
flowchart TB
    User["User Browser (Desktop / Mobile)"] -->|"HTTPS + SPA Routing"| Vercel["React + Vite Frontend (Vercel)"]
    Vercel -->|"REST API + SSE (/api/*) with JWT Bearer"| RenderAPI["FastAPI Backend + APScheduler (Render)"]
    RenderAPI -->|"In-Process Orchestration"| Agents["Multi-Agent Layer (agents/)"]
    Agents -->|"MainAgent + 7 Specialists"| Gemini["Google Gemini API (google-genai)"]
    RenderAPI -->|"SQLAlchemy + Alembic"| DB["PostgreSQL (Render) / SQLite (Local)"]
    RenderAPI -.->|"Optional (When Configured)"| Email["SMTP / Resend Email Service"]
```

### Agent Orchestration Flow (`agents/`)

- **`MainAgent` (`agents/main_agent.py`):** Evaluates incoming user messages using `needs_specialist_routing()`. Pure general conversation uses a fast direct Gemini call/SSE stream; action-oriented requests invoke the planner and `AgentOrchestrator`.
- **`AgentOrchestrator` (`agents/agent_orchestrator.py`):** Coordinates 7 domain agents—`RoutineAgent`, `HealthReminderAgent`, `HouseholdAgent`, `SafetyAgent`, `SocialConnectionAgent`, `WellbeingAgent`, and `VoiceAgent`—and generates structured Care Journey plans and summaries.
- **`GeminiClientWrapper` (`agents/tools/gemini_client.py`):** Singleton `google-genai` client with async/streaming support, configurable timeouts, and automatic model fallback (`GEMINI_MODEL=auto`).

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, React Router DOM 6, Axios, Lucide React, Web Speech API, Web Audio API |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings, APScheduler, SlowAPI |
| **AI & Speech** | Google Gen AI SDK (`google-genai`), `faster-whisper` (optional local CPU INT8 STT) |
| **Database & Migrations** | PostgreSQL (`psycopg[binary]`), SQLite (local dev), SQLAlchemy 2.0, Alembic |
| **Authentication & Security** | JWT (`python-jose[cryptography]`), Argon2 (`pwdlib[argon2]`), custom security headers & log redaction |
| **Email (Optional)** | Python `smtplib` (TLS/SSL) and Resend Python SDK (`resend`) |
| **Testing & Linting** | Pytest, pytest-asyncio, pytest-cov, FastAPI `TestClient`, Ruff |
| **Deployment** | Vercel (Frontend SPA), Render (FastAPI Web Service + Render PostgreSQL) |

---

## Project Structure

```text
SAATHI-AI/
├── agents/                        # Multi-agent AI reasoning layer (no direct DB access)
│   ├── prompts/                   # System prompts for MainAgent and specialist agents
│   ├── schemas/                   # Pydantic schemas for plans, actions, and structured outputs
│   ├── tools/                     # Singleton Gemini client wrapper with fallback & streaming
│   ├── agent_orchestrator.py      # Central orchestrator across domain specialists
│   ├── main_agent.py              # Bilingual planner, fast router, and response synthesizer
│   ├── health_reminder_agent.py   # Health, hydration, appointment, and medicine reminders
│   ├── household_agent.py         # Shopping lists, chores, and bills
│   ├── routine_agent.py           # Morning, evening, and daily routines
│   ├── safety_agent.py            # Consent-based safety check-ins (non-emergency automation)
│   ├── social_connection_agent.py # Family calls, birthdays, and social occasions
│   ├── wellbeing_agent.py         # Stress management, mood check-ins, and personal care
│   └── voice_agent.py             # Bilingual voice replies + optional faster-whisper STT
├── backend/                       # FastAPI REST/SSE backend, auth, scheduler, and ORM
│   ├── alembic/                   # Alembic migration environment and version scripts
│   ├── app/
│   │   ├── middleware/            # JWT auth dependency, SlowAPI rate limiting, security headers
│   │   ├── models/                # 10 SQLAlchemy model modules (30 ORM table classes)
│   │   ├── routers/               # 15 FastAPI router modules (/api/*)
│   │   ├── schemas/               # Request/response Pydantic validation schemas
│   │   ├── services/              # Deterministic business logic, APScheduler, Email, SOS
│   │   ├── utils/                 # Argon2/JWT helpers and secret-redacting logging filter
│   │   ├── config.py              # Pydantic Settings & CORS origin resolver
│   │   ├── database.py            # SQLAlchemy engine (SQLite + PostgreSQL URL normalization)
│   │   └── main.py                # FastAPI app, lifespan, CORS, exception handling, /api/health
│   ├── tests/                     # Pytest unit, API, migration, agent, and E2E test suites
│   ├── alembic.ini                # Alembic configuration
│   ├── requirements.txt           # Python dependencies
│   └── .env.example               # Backend environment variable template
├── frontend/                      # React + Vite single-page application
│   ├── public/                    # Static assets (favicon.svg)
│   ├── src/
│   │   ├── components/            # Reusable UI (SOSButton, SafetySettings, VisitCoordinatorPanel, etc.)
│   │   ├── context/               # AuthContext and AccessibilityContext
│   │   ├── hooks/                 # useSpeech (Web Speech TTS/STT + MediaRecorder)
│   │   ├── layouts/               # DashboardLayout (sidebar, topbar, notifications, accessibility)
│   │   ├── pages/                 # 19 application pages (Landing, Auth, Dashboard, Chat, Safety, etc.)
│   │   ├── services/              # Axios client (API_BASE_URL) and Web Audio soundService
│   │   └── styles/                # Global responsive styles and landing page styles
│   ├── index.html
│   ├── package.json
│   ├── vercel.json                # Vercel SPA rewrite configuration
│   ├── vite.config.js             # Vite config with /api local dev proxy
│   └── .env.example               # Frontend VITE_API_BASE_URL template
├── docs/                          # Project guides (DEMO_GUIDE.md, DEPLOYMENT_GUIDE.md, etc.)
├── .env.example                   # Combined environment variable reference (placeholders only)
├── .gitignore
├── pyproject.toml                 # Ruff linter configuration
└── render.yaml                    # Render Blueprint (PostgreSQL + FastAPI web service)
```

---

## Live Demo

Explore the deployed application directly in your browser:

**[Launch SAATHI AI Live Demo](https://saathi-ai-ecru.vercel.app)**

- Create an account on `/register` (or log in on `/login`) to access your personal workspace.
- Try **AI Companion** with English or Telugu prompts, create a **Care Journey**, add **Medication Notes** or **Routines**, and test **Safety Check-ins** and **SOS Practice/Test Mode** safely.
- *Note: Because the backend runs on Render's free tier, the very first request after idle periods may take 15–30 seconds while the server wakes up.*

---

## Installation and Local Setup

### 1. Prerequisites

- **Python** 3.11 or higher (tested on Python 3.13)
- **Node.js** 18+ and **npm**
- **Git**
- A **Google Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey)

### 2. Clone the Repository

```bash
git clone https://github.com/kotapatijyothsna/SAATHI-AI.git
cd SAATHI-AI
```

### 3. Create Python Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install Backend Dependencies

```bash
pip install -r backend/requirements.txt
```

### 5. Install Frontend Dependencies

```bash
npm --prefix frontend install
```

### 6. Configure Environment Variables

Copy the backend environment template and fill in your local values (at minimum `GEMINI_API_KEY` and a 32+ character `SECRET_KEY`):

**Windows (PowerShell):**
```powershell
Copy-Item backend\.env.example backend\.env
```

**macOS / Linux:**
```bash
cp backend/.env.example backend/.env
```

Generate a secure `SECRET_KEY`:
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

*(Leave `VITE_API_BASE_URL` unset locally so Vite's dev server proxy in `frontend/vite.config.js` forwards `/api` requests to `http://127.0.0.1:8000`.)*

### 7. Run Database Migrations

**Windows (PowerShell):**
```powershell
.\.venv\Scripts\alembic.exe -c backend/alembic.ini upgrade head
```

**macOS / Linux:**
```bash
alembic -c backend/alembic.ini upgrade head
```

### 8. Start the FastAPI Backend

Run from the repository root (`SAATHI-AI`):

**Windows (PowerShell):**
```powershell
.\.venv\Scripts\uvicorn.exe backend.app.main:app --reload --port 8000
```

**macOS / Linux:**
```bash
uvicorn backend.app.main:app --reload --port 8000
```

### 9. Start the React Frontend

In a second terminal:

```bash
npm --prefix frontend run dev -- --port 5173
```

Open `http://localhost:5173` in your browser. Local Swagger docs are available at `http://127.0.0.1:8000/docs`.

---

## Environment Variables

Templates are provided in [`.env.example`](.env.example), [`backend/.env.example`](backend/.env.example), and [`frontend/.env.example`](frontend/.env.example). **Never commit `.env` files or expose backend secrets through `VITE_*` variables.**

| Variable | Scope | Description | Example / Placeholder |
|---|---|---|---|
| `ENVIRONMENT` | Backend | Runtime environment (`development` or `production`) | `development` |
| `DATABASE_URL` | Backend | SQLite URL locally or PostgreSQL URL in production | `sqlite:///./saathi.db` |
| `GEMINI_API_KEY` | Backend | Google Gemini API key (server-side only) | `your_gemini_api_key` |
| `GEMINI_MODEL` | Backend | Model ID or `auto` for automatic fallback selection | `auto` |
| `SECRET_KEY` | Backend | JWT signing key (32+ random characters in production) | `replace_with_a_secure_random_secret` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Backend | JWT expiration lifetime in minutes | `30` |
| `RATE_LIMIT_ENABLED` | Backend | Enables SlowAPI per-IP rate limiting | `true` |
| `FRONTEND_URL` | Backend | Primary frontend URL allowed by CORS | `http://localhost:5173` |
| `BACKEND_URL` | Backend | Backend base URL reference | `http://localhost:8000` |
| `CORS_ORIGINS` | Backend | Comma-separated list of allowed CORS origins | `https://saathi-ai-ecru.vercel.app` |
| `SAATHI_DEMO_MODE` | Backend | Explicit demo mode flag (`false` in production) | `false` |
| `DEFAULT_LANGUAGE` | Backend | Default user language (`en` or `te`) | `en` |
| `TIMEZONE` | Backend | Default IANA timezone | `Asia/Kolkata` |
| `ENABLE_LOCAL_WHISPER` | Backend | Enable server-side `faster-whisper` (`false` on 512 MB RAM tiers) | `false` |
| `WHISPER_MODEL` / `WHISPER_DEVICE` / `WHISPER_COMPUTE_TYPE` | Backend | Whisper model settings (`small`, `cpu`, `int8`) | `small` / `cpu` / `int8` |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_FROM_NAME` | Backend | Optional SMTP credentials (e.g., Gmail App Password) for email alerts | `smtp.gmail.com` / `587` |
| `RESEND_API_KEY` / `EMAIL_FROM` | Backend | Optional Resend API email configuration | `your_resend_api_key` |
| `VITE_API_BASE_URL` | Frontend | Deployed backend origin (without trailing `/api`); unset locally | `https://saathi-ai-backend-ifki.onrender.com` |

---

## API Documentation

Interactive OpenAPI documentation is automatically served by FastAPI:

- **Local Swagger UI:** `http://127.0.0.1:8000/docs`
- **Production Swagger UI:** https://saathi-ai-backend-ifki.onrender.com/docs

### Endpoint Groups

| Router Prefix / Base Path | Purpose | Key Endpoints |
|---|---|---|
| `/` & `/api/health` | Service status & health | `GET /`, `GET /api/health` (DB check, AI/email/Whisper flags) |
| `/api/auth` | Registration, login, profile | `POST /register`, `POST /login`, `GET /me`, `PUT /profile` |
| `/api/dashboard` | Aggregated user summary | `GET /summary` |
| `/api/chat` | AI Companion & SSE streaming | `GET /history`, `POST /message`, `POST /stream`, `POST /confirm` |
| `/api/voice` | Voice Assistant & STT | `GET /status`, `POST /transcribe`, `POST /assist`, `POST /chat`, `POST /command`, `POST /confirm` |
| `/api/medications` | Medicine notes & reminders | `GET /`, `POST /`, `PUT /{id}`, `DELETE /{id}`, `GET /reminders`, `GET /history`, `PATCH /reminders/{id}/complete` |
| `/api/reminders` | Smart reminders | `GET /`, `POST /`, `PUT /{id}`, `PATCH /{id}/complete`, `DELETE /{id}` |
| `/api/routines` | Daily routines | `GET /`, `POST /`, `PUT /{id}`, `PATCH /{id}/complete`, `DELETE /{id}` |
| `/api/household` | Household tasks & groceries | `GET/POST/PUT/DELETE /tasks`, `GET/POST/PUT/DELETE /shopping` |
| `/api/social` | Social reminders & events | `GET/POST/PUT/PATCH/DELETE /reminders`, `GET/POST/PUT/PATCH/DELETE /events` |
| `/api/safety` | Safety, contacts & SOS | `/checkins`, `/contacts`, `/settings`, `/emergency-card`, `/sos`, `/sos/{id}/cancel`, `/delivery-status` |
| `/api/family` & `/api/audit-logs` | Family circle & audit logs | `/invites`, `/members/{id}/permissions`, `/linked-elders`, `/summary`, `/messages`, `/corrections`, `/api/audit-logs` |
| `/api/tasks` & `/api/assistance` | Care tasks & service catalog | `GET /api/assistance/services`, `GET/POST/PUT /api/tasks`, `/approve`, `/assign`, `/respond`, `/status` |
| `/api/journeys` | Visit & refill orchestrator | `POST /understand`, `GET/POST /`, `GET /workload`, `POST /{id}/steps/{step_id}/actions`, `POST /{id}/reschedule` |
| `/api/v1/care-journeys` | Universal AI Care Journeys | `/categories`, `/dashboard`, `GET/POST/PUT/DELETE /{id}`, `POST /{id}/generate-plan`, `/tasks`, `/progress`, `/check-ins`, `/summary` |
| `/api/notifications` | Alerts, preferences & email | `GET /`, `PATCH /{id}/read`, `GET /email-status`, `GET/PUT /preferences`, `PATCH /settings`, `POST /test-email` |

---

## Database Design

SAATHI AI uses **SQLAlchemy 2.0** ORM models managed by **Alembic** migrations (`backend/alembic/versions/`), supporting SQLite for local development and PostgreSQL (`psycopg` v3) in production. `backend/app/database.py` and `backend/alembic/env.py` automatically normalize `postgres://` and `postgresql://` URLs to `postgresql+psycopg://`.

### Core Entities & Relationships

- **Users & Profiles (`users`, `user_profiles`):** `1:1` profile holding language (`en`/`te`), timezone, accessibility settings, emergency card preferences, and safety pause settings. All user records cascade on user deletion.
- **Health, Daily Living & Social (`medications`, `medication_reminders`, `reminders`, `routine_tasks`, `household_tasks`, `shopping_list_items`, `social_reminders`, `social_events`, `event_reminders`):** Owned by `users.id` (`1:N`). `medications` owns `medication_reminders` (`1:N`); `social_events` owns `event_reminders` (`1:N`) for day-before and event-time scheduling.
- **Conversational History (`chat_messages`):** Stores user/assistant turns, agent badges (`agents_used`), and executed action metadata (`actions_json`).
- **Safety & Emergency (`safety_checkins`, `trusted_contacts`, `emergency_events`, `delivery_statuses`, `notifications`, `notification_preferences`):** Tracks consent-gated contacts, test/active SOS events with optional GPS coordinates, per-contact/per-channel delivery records, and sound/email preferences.
- **Family Circle & Care Tasks (`family_members`, `permissions`, `care_tasks`, `family_messages`, `audit_logs`):** Invite-based links between account owners and family caregivers, scoped data/action permissions, shared care tasks with explicit approval/assignment lifecycles, and audit history.
- **Universal Care Journeys & Orchestrator (`care_journey_categories`, `care_journeys`, `care_journey_tasks`, `care_journey_progress`, `care_journey_checkins`, `care_journey_reminders`, `journey_steps`, `journey_change_proposals`):** Stores category templates, AI-generated care plans, task items linked to `reminders` and `medications`, progress snapshots, mood/energy check-ins, dependent visit/refill steps, and reschedule proposals.

---

## Testing

### Backend Tests & Linting

Run the full backend test suite and linter from the repository root (`SAATHI-AI`):

**Windows (PowerShell):**
```powershell
.\.venv\Scripts\pytest.exe backend/tests -v
.\.venv\Scripts\ruff.exe check agents backend
```

**macOS / Linux:**
```bash
pytest backend/tests -v
ruff check agents backend
```

### Frontend Build

```bash
npm --prefix frontend run build
```

### Verified Local Check Results

- **Pytest (`backend/tests`):** **56 passed** (covering multi-agent orchestration, API endpoints, auth & user isolation, Universal Care Journeys, Care Journey orchestrator, medications, SOS test mode, email service validation, PostgreSQL URL normalization, Alembic fresh upgrade, CORS config, and secret redaction).
- **Ruff (`ruff check agents backend`):** **All checks passed** (0 errors).
- **Alembic (`alembic -c backend/alembic.ini upgrade head`):** Cleanly applied all 6 revisions to head `a2b3c4d5e6f7` on a fresh database.
- **Frontend Production Build (`npm --prefix frontend run build`):** Passed (`vite build`, 1682 modules transformed into `dist/`).

---

## Deployment

### Deployed Production Architecture

- **Frontend (Vercel):** https://saathi-ai-ecru.vercel.app
  - Root Directory: `frontend` | Framework Preset: `Vite` | Build Command: `npm run build` | Output Directory: `dist`
  - Environment Variable: `VITE_API_BASE_URL=https://saathi-ai-backend-ifki.onrender.com`
  - SPA routing handled via [`frontend/vercel.json`](frontend/vercel.json) (`/(.*) -> /index.html`).
- **Backend & Database (Render Blueprint via [`render.yaml`](render.yaml)):** https://saathi-ai-backend-ifki.onrender.com
  - Database: Render PostgreSQL (`saathi-ai-db`) connected via `DATABASE_URL`.
  - Build Command: `pip install -r backend/requirements.txt`
  - Start Command: `alembic -c backend/alembic.ini upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers --forwarded-allow-ips="*"`
  - Health Check Path: `/api/health`
  - CORS Configuration: `FRONTEND_URL=https://saathi-ai-ecru.vercel.app` and `CORS_ORIGINS=https://saathi-ai-ecru.vercel.app` (strict origin matching in production; wildcard `*` is never used).

### Live Integration Verification

Verified live between `https://saathi-ai-ecru.vercel.app` and `https://saathi-ai-backend-ifki.onrender.com`:
- CORS preflight allows `https://saathi-ai-ecru.vercel.app` (`200`) and rejects unauthorized origins (`400`).
- Registration, login, JWT persistence across page reloads, logout, and protected route redirects work end-to-end.
- Real Gemini API chat and SSE streaming, medications, reminders, daily routines, trusted contacts, safety check-ins, SOS test mode & cancellation, and Care Journey categories all operate against Render PostgreSQL.

---

## Security and Privacy

- **Password & Token Security:** Passwords are hashed using Argon2 (`pwdlib[argon2]`). Authentication uses signed HS256 JWT Bearer tokens; `SECRET_KEY` is generated and stored exclusively in backend environment variables.
- **Per-User Data Isolation:** Protected endpoints require `get_current_user` and filter all queries by `current_user.id` (or explicitly granted `FamilyPermission` scopes).
- **Secret Protection:** `.env` files, virtual environments, and `.db` files are excluded via `.gitignore`. `GEMINI_API_KEY` and email credentials live strictly on the backend and are never exposed in `VITE_*` variables or frontend bundles. `SecretRedactingFilter` strips Bearer tokens, Google API keys, Resend keys, and database URL passwords from backend logs.
- **CORS & Security Headers:** Production CORS restricts cross-origin access to explicitly configured origins in `CORS_ORIGINS` / `FRONTEND_URL`, paired with `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, and `Permissions-Policy` headers plus SlowAPI rate limiting.
- **Safe SOS Design:** SAATHI AI clearly states that it does **not** automatically dial emergency services (`112`/`108`). SOS features explicit confirmation, a clearly labeled Practice/Test Mode, and per-contact `notify_consent` enforcement.

---

## Current Limitations and Future Enhancements

### Current Limitations

- **Email Delivery Requires Configuration:** External email alerts are currently inactive on the live Render deployment (`email_configured: false`) until SMTP or Resend credentials are added in Render's environment settings.
- **Voice STT on Free Cloud Tier:** `ENABLE_LOCAL_WHISPER` is set to `false` on Render's 512 MB free instance to avoid out-of-memory crashes; browser Web Speech Recognition (HTTPS) and text chat remain available.
- **Single-Worker Scheduler & Cold Starts:** APScheduler runs inside a single Uvicorn worker (`--workers 1`). Render free-tier web services sleep after inactivity, and Render free PostgreSQL databases have tier retention limits.
- **No Native Emergency / Telecom Integrations:** Real emergency service calling, SMS, WhatsApp messaging, and live hospital integrations are not implemented in this version.

### Future Enhancements

- Real emergency service and hospital directory integrations
- SMS and WhatsApp notification channels with verified provider webhooks
- Pre-configured transactional email alerts for scheduled reminders and SOS escalations
- Dedicated speech worker or cloud STT endpoint for server-side Whisper transcription
- Enhanced multi-caregiver real-time coordination and offline-first PWA support

---

## Contributing

Contributions and improvements are welcome:

1. Fork the repository on GitHub.
2. Create a feature branch from `main`:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. Follow local setup instructions, make focused changes, and run verification checks:
   ```bash
   pytest backend/tests -v
   ruff check agents backend
   npm --prefix frontend run build
   ```
4. Commit your changes cleanly (never commit `.env` or `.db` files) and open a Pull Request describing the motivation and test evidence.

---

## License

This repository does not currently include a `LICENSE` file; no open-source license is specified at this time. All rights remain with the repository authors unless a license is added in the future.

---

## Acknowledgements

- [FastAPI](https://fastapi.tiangolo.com/) & [Uvicorn](https://www.uvicorn.org/)
- [React](https://react.dev/) & [Vite](https://vite.dev/)
- [Google Gemini API (`google-genai`)](https://ai.google.dev/)
- [SQLAlchemy](https://www.sqlalchemy.org/) & [Alembic](https://alembic.sqlalchemy.org/)
- [APScheduler](https://apscheduler.readthedocs.io/) & [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- [Vercel](https://vercel.com/) & [Render](https://render.com/)
