# SAATHI AI – Three-Phase Development Plan

**Tagline:** Because everyone deserves a safer, smarter, and more independent life.  
**Product Identity:** Complete AI Life Companion.

---

## Development Environment Constraints
- **Target Hardware:** Intel Core i7-1355U, 16 GB RAM, Intel Iris Xe integrated graphics, Windows.
- **No NVIDIA GPU / No CUDA:** CPU-compatible execution only.
- **AI Strategy:** Cloud-based Gemini reasoning via official `google-genai` SDK; lightweight local CPU INT8 Whisper Small in Phase 2.
- **Architecture Separation:**
  - `agents/` — Multi-agent AI logic, orchestrator, prompts, Pydantic schemas, and tools.
  - `backend/` — FastAPI REST APIs, SQLAlchemy ORM, APScheduler, JWT auth, business services.
  - `frontend/` — React + Vite responsive SaaS UI.

---

## Phase 1 – Foundation and MVP (Current)
**Objective:** Build a fully functioning, database-backed, Gemini-powered SAATHI AI MVP.

### Scope
- **Project Setup:** Modular `agents/`, `backend/`, `frontend/`, `docs/`, `.gitignore`, `.env.example`.
- **Database (SQLite + SQLAlchemy):** Core schema covering Users, UserProfiles, Reminders, RoutineTasks, HouseholdTasks, ShoppingListItems, ChatMessages, Notifications, plus Phase 2-ready models (SafetyCheckins, TrustedContacts, SocialReminders, UserMemories).
- **Authentication & Security:** User registration, login, logout, Argon2 password hashing (`pwdlib[argon2]`), JWT tokens (`python-jose`), protected endpoints, strict per-user data isolation.
- **Backend APIs (FastAPI + APScheduler):**
  - Auth (`/api/auth/register`, `/api/auth/login`, `/api/auth/me`, `/api/auth/profile`)
  - Dashboard (`/api/dashboard/summary`)
  - Chat (`/api/chat/message`, `/api/chat/history`)
  - Reminders (`/api/reminders` CRUD + complete + APScheduler persistence)
  - Routines (`/api/routines` CRUD + morning/evening/daily + complete)
  - Household (`/api/household/tasks` CRUD + `/api/household/shopping` CRUD)
  - Notifications (`/api/notifications` + read status)
- **Multi-Agent System (Phase 1 Active Agents):**
  - `MainAgent` (`agents/main_agent.py`)
  - `AgentOrchestrator` (`agents/agent_orchestrator.py`)
  - `RoutineAgent` (`agents/routine_agent.py`)
  - `HealthReminderAgent` (`agents/health_reminder_agent.py`) — strict non-diagnostic safety guardrails
  - `HouseholdAgent` (`agents/household_agent.py`)
- **Frontend (React + Vite):** Landing Page, Registration, Login, Dashboard, AI Companion Chat, My Routine, Reminders, Household Management, Profile & Settings.
- **Verification:** Pytest API/DB/agent tests and live end-to-end backend + frontend verification.

---

## Phase 2 – Voice, Safety and Advanced Multi-Agent Integration (Pending Approval)
**Objective:** Add multilingual voice interaction (English & Telugu) and consent-based safety, social, and memory companions.

### Planned Scope
- **Voice AI (`VoiceAgent`):** `faster-whisper` (`small`, `cpu`, `int8`), Telugu & English transcription, audio validation, single-load model caching, `/api/voice/transcribe`, Browser Web Speech API TTS with graceful text fallback.
- **Safety (`SafetyAgent`):** Scheduled check-ins, grace periods, trusted contacts CRUD, consent-based notification workflows, clearly labeled test/simulation mode.
- **Social Connection (`SocialConnectionAgent`):** Important dates, birthdays, family call reminders, activity suggestions.
- **Personal Memory (`MemoryAgent`):** User-approved memory storage, review, editing, and deletion.
- **Notifications:** Enhanced in-app alerts, browser notifications, optional Resend email integration.

---

## Phase 3 – Production, Security and Deployment (Pending Approval)
**Objective:** Harden security, migrate to PostgreSQL/Alembic, polish UX, and prepare hackathon deployment & demo.

### Planned Scope
- **Database & Migrations:** PostgreSQL support (`psycopg[binary]`) and Alembic migrations.
- **Security & Reliability:** Rate limiting (`slowapi`), CORS/header hardening, structured logging, error boundaries, scheduler restart persistence checks.
- **UI/UX Polish:** Mobile responsiveness audit, loading skeletons, accessibility improvements.
- **Quality & Docs:** `pytest-cov`, `ruff`, deployment guides for Vercel (frontend) & Render (backend), Whisper RAM footprint verification, and 5-minute hackathon demo script.
