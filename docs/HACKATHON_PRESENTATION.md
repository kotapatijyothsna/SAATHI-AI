# SAATHI AI – Hackathon Presentation Outline

## 1. Title
**SAATHI AI** — *Because everyone deserves a safer, smarter, and more independent life.*  
**Complete AI Life Companion**

## 2. The Problem
- Millions of people living independently—elderly individuals, students away from family, working professionals, and women living alone—juggle fragmented apps for reminders, routines, groceries, bills, and family check-ins.
- Most tools are passive checklists, English-only, or require multiple separate subscriptions.

## 3. Our Solution
SAATHI AI brings daily assistance into **one unified, multilingual, multi-agent platform** powered by **9 specialized AI agents** coordinated by a central orchestrator:
1. **Main Agent** — Natural-language understanding & honest synthesis grounded in real DB saves.
2. **Agent Orchestrator** — Multi-domain routing and error isolation.
3. **Routine Agent** — Morning, evening, and daily habit management.
4. **Health Reminder Agent** — User-instructed medication, hydration, and appointment reminders (non-diagnostic guardrails).
5. **Safety Agent** — Consent-based scheduled check-ins, grace periods, trusted contacts, and test mode.
6. **Household Agent** — Groceries, shopping lists, chores, cleaning, and bills.
7. **Social Connection Agent** — Family calls, birthdays, and occasions.
8. **Voice Agent** — CPU-friendly English & Telugu `faster-whisper` (`small`, `int8`) + Web Speech TTS with text fallback.
9. **Memory Agent** — Consent-controlled personalization that users can inspect, edit, and delete anytime.

## 4. Safety, Privacy & Cost-First Engineering
- **No GPU / No Paid Voice Lock-in:** Runs on standard CPU (`i7-1355U`, 16 GB RAM) using free-first tools (Gemini API, `faster-whisper` CPU INT8, Web Speech API, SQLite -> PostgreSQL).
- **Strict Ethics:** Medical safety refusals, consent-only memory & trusted contacts, and transparent test-mode safety drills (never claims hardware-free fall detection or auto-calls emergency services).
