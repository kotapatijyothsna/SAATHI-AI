# SAATHI AI

**Because everyone deserves a safer, smarter, and more independent life.**  
*Complete AI Life Companion*

SAATHI AI is a modular, production-ready, multi-agent AI life companion built for people living alone, elderly individuals living independently, students away from home, working professionals, and anyone managing everyday life responsibilities.

---

## Implemented Architecture

### 1. High-Speed Multi-Agent System (`agents/`)
- **`MainAgent`** (`agents/main_agent.py`): Multilingual (English & Telugu) assistant with fast direct streaming for general queries, selective specialist routing, async non-blocking Gemini calls, cached client/model resolution, timeouts, and honest response synthesis grounded strictly in database results.
- **`AgentOrchestrator`** (`agents/agent_orchestrator.py`): Selective routing across specialized agents when task/DB actions are needed.
- **`RoutineAgent`** (`agents/routine_agent.py`): Morning, evening, and daily routine tasks.
- **`HealthReminderAgent`** (`agents/health_reminder_agent.py`): Smart, water, appointment, and user-instructed reminders with non-diagnostic safety guardrails.
- **`SafetyAgent`** (`agents/safety_agent.py`): Consent-based safety check-ins, grace periods, trusted contacts, and test-mode drills.
- **`HouseholdAgent`** (`agents/household_agent.py`): Shopping lists, groceries, chores, cleaning schedules, and bills.
- **`SocialConnectionAgent`** (`agents/social_connection_agent.py`): Family calls, birthdays, and occasions.
- **`VoiceAgent`** (`agents/voice_agent.py`): Dedicated voice agent independent of text chat, combining `faster-whisper` (`small`, `cpu`, `int8`, zero CUDA) with fast direct bilingual voice AI responses reusing the singleton Gemini client.

### 2. Backend (`backend/`)
- **FastAPI + Uvicorn + APScheduler** with persistent startup sync for reminders, medications, routines, safety check-ins, and social event reminders.
- **Medication Notes** (`backend/app/routers/medications.py`): User-entered medication schedule, tablet counts, instructions, completion tracking, and history with non-prescriptive medical safety banners.
- **SOS Emergency & Nearby Facilities** (`backend/app/services/EmergencyService.py`, `NearbyPlacesService.py`, `WhatsAppService.py`): Confirmation modal, browser GPS + Google Maps link, Resend API email alerts, optional official WhatsApp Business Cloud API alerts, duplicate protection, per-contact/per-channel delivery status, and nearby verified Hospitals / Police / Fire Stations (Google Places or free OpenStreetMap Overpass).
- **Social Events & 1-Day-Before Reminders** (`backend/app/routers/social.py`): Meetings & events CRUD, attendance tracking (`attending`, `not_attending`, `pending`), and timezone-aware APScheduler 1-day-before + event-time notifications.
- **Database & Migrations:** SQLite (local) and PostgreSQL (`psycopg[binary]`) managed by **Alembic** (`backend/alembic/`).

### 3. Frontend (`frontend/`)
- **React + Vite + React Router + Axios + Lucide React**.
- Dedicated pages: Landing, Register, Login, Dashboard, AI Companion (SSE streaming + typing indicator), Voice Assistant, Medication Notes, SOS Emergency, Trusted Contacts (Email & WhatsApp), Social Connection, Reminders, My Routine, Household, Notifications, and Settings.
- **Centralized Notification Sound Service** (`frontend/src/services/soundService.js`): Web Audio API alert chimes with autoplay unlock, enable/disable toggle, volume slider, duplicate sound suppression, and visual fallback alerts.

---

## Quick Start (Windows PowerShell)

1. **Configure Environment (`backend/.env`):**
   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```
   Configure:
   - `GEMINI_API_KEY`: From Google AI Studio (`https://aistudio.google.com/apikey`).
   - `SECRET_KEY`: Secure 32+ character random secret.
   - `RESEND_API_KEY` & `EMAIL_FROM`: From Resend (`https://resend.com/api-keys`). Use `SAATHI AI <onboarding@resend.dev>` for account-owner testing, or verify your custom domain at `https://resend.com/domains` to email external trusted contacts.
   - Optional **WhatsApp Business Cloud API**: `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_API_VERSION` (e.g. `v20.0`), and an approved Meta template `WHATSAPP_TEMPLATE_NAME` (`saathi_sos_alert`, `WHATSAPP_TEMPLATE_LANGUAGE=en_US`).
   - Optional **Google Places API**: `GOOGLE_PLACES_API_KEY` (if omitted, Nearby Facilities automatically uses the free OpenStreetMap Overpass API).

2. **Run Database Migrations:**
   ```powershell
   .\.venv\Scripts\alembic.exe -c backend/alembic.ini upgrade head
   ```

3. **Start Backend (Terminal 1):**
   ```powershell
   .\.venv\Scripts\uvicorn.exe backend.app.main:app --reload --port 8000
   ```

4. **Start Frontend (Terminal 2):**
   ```powershell
   npm --prefix frontend run dev -- --port 5173
   ```
   Open: `http://127.0.0.1:5173`

5. **Run Tests, Linter & Frontend Build:**
   ```powershell
   .\.venv\Scripts\ruff.exe check agents backend
   .\.venv\Scripts\pytest.exe backend/tests -v
   npm --prefix frontend run build
   ```
