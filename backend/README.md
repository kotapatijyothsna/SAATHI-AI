# SAATHI AI – Backend (`backend/`)

FastAPI + SQLAlchemy + APScheduler backend for SAATHI AI.

## Setup (Windows PowerShell)

1. Copy environment template:
   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```
2. Obtain a Google Gemini API key from Google AI Studio (`https://aistudio.google.com/apikey`) and set `GEMINI_API_KEY` and a secure `SECRET_KEY` in `backend\.env`.
3. Run the API server from the project root:
   ```powershell
   .\.venv\Scripts\uvicorn.exe backend.app.main:app --reload --port 8000
   ```
4. Run tests:
   ```powershell
   .\.venv\Scripts\pytest.exe backend/tests -v
   ```
