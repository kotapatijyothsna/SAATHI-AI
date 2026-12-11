# SAATHI AI

**Because everyone deserves a safer, smarter, and more independent life.**  
*Complete AI Life Companion*

SAATHI AI is a modular, production-ready, multi-agent AI life companion built for people living alone, elderly individuals living independently, students away from home, working professionals, and anyone managing everyday life responsibilities.

---

## Implemented Architecture (Phases 1, 2 & 3 Complete)

### 1. Nine-Agent System (`agents/`)
- **`MainAgent`** (`agents/main_agent.py`): Multilingual (English & Telugu) intent planner, clarifier, and honest response synthesizer grounded in actual backend DB results.
- **`AgentOrchestrator`** (`agents/agent_orchestrator.py`): Multi-domain routing, coordination, and error isolation.
- **`RoutineAgent`** (`agents/routine_agent.py`): Morning, evening, and daily routine tasks.
- **`HealthReminderAgent`** (`agents/health_reminder_agent.py`): Smart, water, appointment, and user-instructed medication reminders with strict non-diagnostic safety guardrails.
- **`SafetyAgent`** (`agents/safety_agent.py`): Consent-based safety check-ins, grace periods, trusted contacts, and `[TEST MODE - SIMULATED]` drills.
- **`HouseholdAgent`** (`agents/household_agent.py`): Shopping lists, groceries, chores, cleaning schedules, and bills.
- **`SocialConnectionAgent`** (`agents/social_connection_agent.py`): Family calls, birthdays, and important occasions.
- **`VoiceAgent`** (`agents/voice_agent.py`): `faster-whisper` (`small`, `cpu`, `int8`, zero CUDA) singleton speech-to-text for English and Telugu.
- **`MemoryAgent`** (`agents/memory_agent.py`): Consent-gated personal preferences with secret-keyword filtering.

### 2. Backend (`backend/`)
- **FastAPI + Uvicorn + APScheduler** with startup database sync across restarts.
- **Database & Migrations:** SQLite (local) and PostgreSQL (`psycopg[binary]`) managed by **Alembic** (`backend/alembic/`).
- **Security Hardening:** Argon2 password hashing (`pwdlib[argon2]`), JWT bearer auth, per-user data isolation, `slowapi` rate limiting, HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`), and secret-redacting structured logging.

### 3. Frontend (`frontend/`)
- **React 18 + Vite + React Router + Axios + Lucide React**.
- 13 responsive pages: Landing, Register, Login, Dashboard, AI Companion Chat (with Mic & Web Speech API TTS), My Routine, Reminders, Safety Check-ins, Trusted Contacts, Household, Social Connections, Memory, and Profile & Settings.
- Global `ErrorBoundary`, accessible focus outlines, `vercel.json` SPA routing.

---

## Documentation
- [Three-Phase Development Plan](DEVELOPMENT_PLAN.md)
- [Production & Deployment Guide](docs/DEPLOYMENT_GUIDE.md)
- [Hackathon Presentation Outline](docs/HACKATHON_PRESENTATION.md)
- [5-Minute Demo Guide](docs/DEMO_GUIDE.md)

---

## Quick Start (Windows PowerShell)

1. **Configure Environment:**
   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```
   Set `GEMINI_API_KEY` (from Google AI Studio: `https://aistudio.google.com/apikey`) and a 32+ character `SECRET_KEY` in `backend\.env`.

2. **Run Database Migrations (optional locally; required for PostgreSQL):**
   ```powershell
   .\.venv\Scripts\alembic.exe -c backend/alembic.ini upgrade head
   ```

3. **Start Backend (Terminal 1):**
   ```powershell
   .\.venv\Scripts\uvicorn.exe backend.app.main:app --reload --port 8000
   ```

4. **Start Frontend (Terminal 2):**
   ```powershell
   npm --prefix frontend run dev
   ```
   Open: `http://127.0.0.1:5173`

5. **Run Tests & Linter:**
   ```powershell
   .\.venv\Scripts\ruff.exe check agents backend
   .\.venv\Scripts\pytest.exe backend/tests --cov=backend --cov=agents -v
   ```
