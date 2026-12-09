# Changelog & Audit Log

All notable changes to this project are recorded here chronologically (newest first), following the Mandatory Change Audit & Verification protocol.

## [2026-12-09 18:49:03 +05:30] - Step 5: Implement Non-Blocking Agent SDK Helper (sdk/logger.py) and E2E Tests
- **Objective / User Request**: Implement the drop-in `log_event()` SDK helper in `sdk/logger.py` for real agents (such as the WhatsApp bot) so events POST asynchronously without blocking or crashing the host agent, and verify end-to-end delivery.
- **Category**: Backend
- **Summary of Changes**: Implemented stdlib-only `configure()` and `log_event()` in `sdk/logger.py` using daemon background threads (`urllib.request`, 2s default timeout, UTC timestamp capture at call time, and exception-safe warning logging on failure); created `backend/tests/test_sdk.py` covering live HTTP delivery through FastAPI + SQLite and unreachable-server resilience; and updated `README.md` with SDK usage and run/test instructions.
- **Files Affected**:
  - `[MODIFIED]` sdk/logger.py -> Implemented `configure()`, `_build_payload()`, `_post_payload()`, and non-blocking `log_event()`.
  - `[CREATED]` backend/tests/test_sdk.py -> Added `test_log_event_sends_real_http_post_in_background` and `test_log_event_never_raises_when_server_unreachable`.
  - `[MODIFIED]` README.md -> Updated run/test section and added `sdk/logger.py` usage instructions.
- **Verification & Testing Proof**:
  - `python -m pytest backend/tests -v` -> `15 passed in 2.79s` (13 DB/API tests in `test_logs.py` + 2 SDK E2E/failure-resilience tests in `test_sdk.py`), Exit Code 0.
  - `python -m compileall -q backend/app backend/tests sdk` -> Exit Code 0.
- **Deployment Status**: Local Only
- **Rollback Safety**: Delete `backend/tests/test_sdk.py` and revert `sdk/logger.py` and `README.md` via `git checkout -- sdk/logger.py README.md`.

## [2026-12-09 18:17:02 +05:30] - Step 4: Implement Log Query Endpoint (GET /logs) and Summary Stats (GET /stats/summary)
- **Objective / User Request**: Add parameterized log querying (`GET /logs` with `agent_name`, `since`, `event_type`, `status`, `limit`) and aggregate observability metrics (`GET /stats/summary` returning counts, error rate, average latency, total cost, and event-type breakdown), along with automated tests.
- **Category**: Backend
- **Summary of Changes**: Added `StatsSummaryResponse` in `backend/app/schemas.py`; implemented `resolve_since()`, shared `_build_where_clause()`, `get_logs()`, and `get_stats_summary()` in `backend/app/crud.py`; added `validate_since_param()` and `GET /logs` in `backend/app/routers/logs.py`; implemented `GET /stats/summary` in `backend/app/routers/stats.py`; mounted `stats_router` in `backend/app/main.py`; and added empty-DB, filter, aggregation, and invalid-`since` tests in `backend/tests/test_logs.py`.
- **Files Affected**:
  - `[MODIFIED]` backend/app/schemas.py -> Added `StatsSummaryResponse` Pydantic model.
  - `[MODIFIED]` backend/app/crud.py -> Added `resolve_since()`, `_build_where_clause()`, `_row_to_dict()`, `get_logs()`, and `get_stats_summary()`.
  - `[MODIFIED]` backend/app/routers/logs.py -> Added `validate_since_param()` and `GET /logs` endpoint.
  - `[MODIFIED]` backend/app/routers/stats.py -> Added `GET /stats/summary` endpoint reusing `get_db` and `validate_since_param`.
  - `[MODIFIED]` backend/app/main.py -> Registered `stats_router` on the FastAPI app.
  - `[MODIFIED]` backend/tests/test_logs.py -> Added `_seed_varied_logs()` and 4 tests covering empty DB, `GET /logs` filters, `GET /stats/summary` math, and `422` on invalid `since`.
- **Verification & Testing Proof**:
  - `python -m pytest backend/tests/test_logs.py -v` -> `13 passed in 1.64s` (0 warnings), Exit Code 0.
  - `python -m compileall -q backend/app backend/tests sdk` -> Exit Code 0.
- **Deployment Status**: Local Only
- **Rollback Safety**: Revert the six code files via `git checkout -- backend/app/schemas.py backend/app/crud.py backend/app/routers/logs.py backend/app/routers/stats.py backend/app/main.py backend/tests/test_logs.py`.

## [2026-12-09 18:02:07 +05:30] - Step 3: Implement Log Ingestion API (POST /logs), Validation, and FastAPI Entrypoint
- **Objective / User Request**: Implement Pydantic validation schemas, SQLite insert CRUD logic, `POST /logs` endpoint, FastAPI app entrypoint with startup DB initialization and `/health`, plus automated `TestClient` tests.
- **Category**: Backend
- **Summary of Changes**: Added `check_same_thread=False` and `get_db()` dependency in `backend/app/database.py` for safe FastAPI request-scoped SQLite connections; defined `LogCreate` and `LogResponse` schemas in `backend/app/schemas.py`; implemented UTC timestamp normalization and parameterized `insert_log()` in `backend/app/crud.py`; wired `POST /logs` (`201 Created`) in `backend/app/routers/logs.py`; configured `FastAPI` lifespan `init_db()` and `GET /health` in `backend/app/main.py`; and expanded `backend/tests/test_logs.py` with `TestClient` endpoint and validation tests.
- **Files Affected**:
  - `[MODIFIED]` backend/app/database.py -> Enabled `check_same_thread=False` in `get_connection()` and added `get_db()` FastAPI dependency.
  - `[MODIFIED]` backend/app/schemas.py -> Added `LogCreate` and `LogResponse` Pydantic models with `status` (`"success" | "failure"`), non-negative checks, and whitespace trimming.
  - `[MODIFIED]` backend/app/crud.py -> Added `_normalize_timestamp()` (UTC ISO-8601) and parameterized `insert_log()` with JSON metadata serialization.
  - `[MODIFIED]` backend/app/routers/logs.py -> Added `POST /logs` router endpoint returning `201 Created`.
  - `[MODIFIED]` backend/app/main.py -> Added `FastAPI` app, `lifespan` DB initialization, `GET /health`, and `logs` router mounting.
  - `[MODIFIED]` backend/tests/test_logs.py -> Added isolated `test_client` fixture and 7 API/validation tests for `/health` and `POST /logs`.
- **Verification & Testing Proof**:
  - `python -m pytest backend/tests/test_logs.py -v` -> `9 passed in 1.63s` (2 DB schema/row tests + 7 FastAPI `TestClient` tests covering `/health`, `POST /logs` defaults, UTC normalization, JSON `metadata`, and `422` validation rejections), Exit Code 0.
  - `python -m compileall -q backend/app backend/tests sdk` -> Exit Code 0.
- **Deployment Status**: Local Only
- **Rollback Safety**: Revert the six modified files via `git checkout -- backend/app/database.py backend/app/schemas.py backend/app/crud.py backend/app/routers/logs.py backend/app/main.py backend/tests/test_logs.py`.

## [2026-12-09 16:14:56 +05:30] - Step 2: Implement SQLite Schema, WAL Connection Helper, and DB Tests
- **Objective / User Request**: Define the 10-column `logs` table (`id`, `timestamp`, `agent_name`, `event_type`, `duration_ms`, `status`, `detail`, nullable `cost_estimate`, plus nullable reserved `trace_id` and `metadata`), add indexes on `agent_name` and `timestamp`, implement a SQLite connection + `init_db` helper with WAL mode enabled, and verify with tests.
- **Category**: Database
- **Summary of Changes**: Implemented `.env` and path resolution in `backend/app/config.py`, defined the explicit 10-column `logs` table and `agent_name`/`timestamp` indexes in `backend/app/models.py` (leaving `trace_id` and `metadata` unindexed for now), implemented `get_connection()` (with `sqlite3.Row`, `PRAGMA journal_mode=WAL;`, and `PRAGMA busy_timeout=5000;`) and `init_db()` in `backend/app/database.py`, and added automated schema/WAL/nullable-row tests in `backend/tests/test_logs.py`.
- **Files Affected**:
  - `[MODIFIED]` backend/app/config.py -> Implemented `Settings`, `.env` loader, and `DATABASE_PATH` resolution anchored to `backend/`.
  - `[MODIFIED]` backend/app/models.py -> Defined `LOGS_TABLE_COLUMNS`, `CREATE_LOGS_TABLE_SQL` (10 columns), and `CREATE_LOGS_INDEXES_SQL` (`idx_logs_agent_name`, `idx_logs_timestamp`).
  - `[MODIFIED]` backend/app/database.py -> Implemented `_prepare_db_path()`, `get_connection()` (WAL mode + `sqlite3.Row`), and `init_db()`.
  - `[MODIFIED]` backend/tests/test_logs.py -> Added `test_init_db_creates_schema_indexes_and_wal_mode` and `test_insert_and_read_nullable_and_metadata_fields`.
- **Verification & Testing Proof**:
  - `python -m pytest backend/tests/test_logs.py -v` -> `2 passed in 0.19s`, Exit Code 0.
  - `.\backend\.venv\Scripts\python.exe -c "..."` (`init_db()` & PRAGMA inspection) -> Created `backend/data/observability.db`, `WAL: wal`, 10 columns verified, indexes `['idx_logs_timestamp', 'idx_logs_agent_name']` verified, Exit Code 0.
- **Deployment Status**: Local Only
- **Rollback Safety**: Revert the four modified files via `git checkout -- backend/app/config.py backend/app/models.py backend/app/database.py backend/tests/test_logs.py` and delete `backend/data/observability.db*` if resetting the local DB.

## [2026-12-09 00:28:15 +05:30] - Step 1: Initialize Project Scaffold, Config, and Audit Log
- **Objective / User Request**: Create the Step 1 project folder structure, configuration templates, documentation, Python package stubs, and mandatory `CHANGELOG.md` audit log so dependencies can be installed and pushed to GitHub.
- **Category**: Configuration
- **Summary of Changes**: Created `CHANGELOG.md` at the repository root, added `README.md` and `.gitignore`, configured `backend/.env.example` and local `backend/.env`, added `backend/requirements.txt`, documented SQLite v1 schema reset rules in `backend/migrations/README.md`, and scaffolded `backend/app/`, `backend/tests/`, `backend/data/`, `sdk/`, and `frontend/` with clean module stubs.
- **Files Affected**:
  - `[CREATED]` CHANGELOG.md -> Initialized mandatory audit log with this entry.
  - `[CREATED]` .gitignore -> Added rules to ignore `.venv/`, `__pycache__/`, `.env`, `.pytest_cache/`, and SQLite `.db` files while keeping `.env.example`.
  - `[CREATED]` README.md -> Added project overview, structure map, and Windows setup/run instructions.
  - `[CREATED]` backend/.env.example -> Added safe environment variable template (`APP_NAME`, `ENVIRONMENT`, `DATABASE_PATH`, `HOST`, `PORT`).
  - `[CREATED]` backend/.env -> Created local development environment file (gitignored).
  - `[CREATED]` backend/requirements.txt -> Added `fastapi`, `uvicorn[standard]`, `pydantic-settings`, `pytest`, and `httpx`.
  - `[CREATED]` backend/data/.gitkeep -> Preserved empty runtime data directory in Git.
  - `[CREATED]` backend/migrations/README.md -> Documented v1 schema recreation workflow vs future Alembic migrations.
  - `[CREATED]` backend/app/__init__.py -> Marked `app` as a Python package.
  - `[CREATED]` backend/app/config.py -> Placeholder stub for Step 2 settings loader.
  - `[CREATED]` backend/app/models.py -> Placeholder stub for Step 2 explicit SQLite schema definitions.
  - `[CREATED]` backend/app/database.py -> Placeholder stub for Step 2 SQLite connection and WAL setup.
  - `[CREATED]` backend/app/schemas.py -> Placeholder stub for Step 3 Pydantic request/response models.
  - `[CREATED]` backend/app/crud.py -> Placeholder stub for Steps 3–4 SQL query helpers.
  - `[CREATED]` backend/app/main.py -> Placeholder stub for Step 3 FastAPI entrypoint.
  - `[CREATED]` backend/app/routers/__init__.py -> Marked `routers` as a Python subpackage.
  - `[CREATED]` backend/app/routers/logs.py -> Placeholder stub for Steps 3–4 `/logs` endpoints.
  - `[CREATED]` backend/app/routers/stats.py -> Placeholder stub for Step 4 `/stats/summary` endpoint.
  - `[CREATED]` backend/tests/__init__.py -> Marked `tests` as a Python package.
  - `[CREATED]` backend/tests/test_logs.py -> Placeholder stub for backend automated tests.
  - `[CREATED]` sdk/logger.py -> Placeholder stub for Step 5 non-blocking `log_event()` agent helper.
  - `[CREATED]` frontend/.gitkeep -> Preserved empty `frontend/` directory in Git.
- **Verification & Testing Proof**:
  - `python -m compileall -q backend sdk` -> Output: `COMPILE_OK`, Exit Code 0 (all Python stubs compile cleanly).
  - `git status --short --untracked-files=all` -> Exit Code 0; confirmed 21 intended files are untracked/ready to commit and `backend/.env` + `__pycache__/` are properly excluded by `.gitignore`.
- **Deployment Status**: Local Only
- **Rollback Safety**: Delete the newly created files/folders or run `git clean -fd` (keeping `.git` intact) to revert to the initial empty directories.
