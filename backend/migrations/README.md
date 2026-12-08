# Database Schema & Migrations Note

During early v1 development, we intentionally skip Alembic to keep things simple while iterating on columns.

**Important SQLite rule:** `CREATE TABLE IF NOT EXISTS` does **not** alter an existing `.db` file when you add or change columns in `app/models.py`.

- **During v1 dev (safe to reset):** Delete `backend/data/observability.db` (and any `-wal` / `-shm` files) and restart the server so SQLite recreates the schema cleanly.
- **Once real production logs exist (v2+):** Add Alembic (or a `PRAGMA user_version` migration script) here before altering any tables.
