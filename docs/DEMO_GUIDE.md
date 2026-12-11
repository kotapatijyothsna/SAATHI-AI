# SAATHI AI – 5-Minute Hackathon Demonstration Guide

Follow this 13-step live demo script (all actions persist to the real database).

---

### Pre-Demo Checklist (2 minutes before)
1. Ensure `backend/.env` has a valid `GEMINI_API_KEY` and `SECRET_KEY`.
2. Start backend: `.\.venv\Scripts\uvicorn.exe backend.app.main:app --port 8000`
3. Start frontend: `npm --prefix frontend run dev`
4. Open `http://127.0.0.1:5173` in Chrome/Edge.

---

### 5-Minute Demo Sequence

1. **Introduce the Problem (0:00–0:30):** Explain how people living alone rely on fragmented apps for routines, reminders, groceries, and family check-ins.
2. **Explain SAATHI AI (0:30–0:50):** Show the Landing Page and tagline: *"Because everyone deserves a safer, smarter, and more independent life."*
3. **Registration & Dashboard (0:50–1:25):** Register a fresh account (or log in) and show the live Dashboard pulling real data from `/api/dashboard/summary`.
4. **Ask AI to Create a Reminder (1:25–1:55):** In **AI Companion Chat**, type: *"Create a reminder for 8 PM to drink water."* Highlight the `main` and `health_reminder` agent badges and action confirmation badge.
5. **Show Reminder Saved in Database (1:55–2:15):** Navigate to **Reminders** and show the newly persisted reminder from SQLite/PostgreSQL.
6. **Create a Daily Routine (2:15–2:40):** Open **My Routine**, add *"Morning walk"* (`06:30`), mark it complete, and show the live progress bar update.
7. **Demonstrate English Voice Input (2:40–3:10):** In **AI Companion Chat**, select `Voice: English`, click **Speak**, say *"Add milk and bread to my shopping list"*, click **Stop**, and show Whisper transcription + Household Agent saving both items.
8. **Demonstrate Telugu Voice Input (3:10–3:40):** Select `Voice: Telugu (తెలుగు)`, speak a Telugu request (or upload a pre-recorded Telugu sample via the Upload button), and show Telugu transcription + response (and Web Speech TTS or clean text fallback).
9. **Show Household Management (3:40–4:00):** Open **Household** to show the shopping list items saved by Voice/AI alongside chores and bills.
10. **Demonstrate Safety Check-in in Test Mode (4:00–4:25):** Open **Trusted Contacts**, add a contact with **Notification Consent** enabled; open **Safety**, create a **Test Mode** check-in, click **Simulate Alert**, and open **Alerts** to show the clearly labeled `[TEST MODE - SIMULATED]` notification.
11. **Show Trusted Contact & Consent Workflow (4:25–4:40):** Explain that contacts are never notified without explicit consent and missed check-ins never trigger unverified emergency calls.
12. **Explain Multi-Agent Architecture (4:40–4:50):** Briefly recap `MainAgent` -> `AgentOrchestrator` -> 7 specialized domain agents + `MemoryAgent`.
13. **Real-World Impact (4:50–5:00):** Close with how SAATHI AI empowers elderly individuals, students, and anyone living independently.
