# AI Agent Observability Dashboard

A lightweight, passive observability backend (FastAPI + SQLite), drop-in agent SDK, and dashboard to monitor what your AI agents (such as a WhatsApp bot) are doing: latency, token usage, estimated cost, tool failures, and conversation traces.

> **Mental model:** Passive mirror, not a manager. Your agent fires and forgets events via `POST /logs`; this service stores and summarizes them without blocking or controlling your agent.

---

## Project Structure

```text
AI observability Dashboard/
├── README.md                 # Project overview & how to run/test
├── CHANGELOG.md              # Mandatory audit log of every change (newest first)
├── .gitignore                # Ignores .venv/, .env, __pycache__/, and SQLite .db files
├── backend/
│   ├── .env.example          # Committed template of config variables
│   ├── .env                  # Local config (gitignored; copy from .env.example)
│   ├── requirements.txt      # Python dependencies
│   ├── data/                 # Runtime directory for observability.db
│   ├── migrations/           # Schema change notes (v1 recreate rule -> Alembic later)
│   ├── app/
│   │   ├── config.py         # Loads environment settings
│   │   ├── models.py         # Explicit SQLite table & index definitions
│   │   ├── database.py       # SQLite connection, WAL mode, schema initialization
│   │   ├── schemas.py        # Pydantic request/response models
│   │   ├── crud.py           # SQL queries (insert_log, get_logs, get_summary)
│   │   ├── main.py           # FastAPI entrypoint & router wiring
│   │   └── routers/          # HTTP endpoints (logs, stats)
│   └── tests/                # Automated pytest checks
├── sdk/
│   └── logger.py             # Standalone non-blocking log_event() helper for agents
└── frontend/                 # Dashboard UI (built after backend endpoints are ready)
```

---

## Setup & Installation (Windows PowerShell)

1. **Create and activate a virtual environment** inside `backend/`:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Create your local `.env`** (if you cloned this repo fresh):
   ```powershell
   Copy-Item .env.example .env
   ```

---

## Running & Testing (Available once Step 2–4 are implemented)

- **Start the FastAPI dev server:**
  ```powershell
  uvicorn app.main:app --reload
  ```
  Interactive API docs will be available at `http://127.0.0.1:8000/docs`.

- **Run automated tests:**
  ```powershell
  pytest
  ```
