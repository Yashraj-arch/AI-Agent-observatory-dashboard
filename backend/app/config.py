"""Application configuration loaded from backend/.env and environment variables."""

from dataclasses import dataclass
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"


def _load_env_file(env_path: Path) -> None:
    """Populate os.environ from a .env file without overriding existing env vars."""
    if not env_path.is_file():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def resolve_database_path(raw_path: str) -> Path:
    """Resolve DATABASE_PATH relative to backend/ when a relative path is given."""
    path = Path(raw_path)
    if path.is_absolute():
        return path
    return (BACKEND_DIR / path).resolve()


@dataclass(frozen=True)
class Settings:
    """Typed application settings."""

    app_name: str
    environment: str
    database_path: Path
    host: str
    port: int


def load_settings(env_file: Path = DEFAULT_ENV_FILE) -> Settings:
    """Load settings from environment variables (with optional backend/.env fallback)."""
    _load_env_file(env_file)
    return Settings(
        app_name=os.getenv("APP_NAME", "AI Agent Observability API"),
        environment=os.getenv("ENVIRONMENT", "development"),
        database_path=resolve_database_path(
            os.getenv("DATABASE_PATH", "data/observability.db")
        ),
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
    )


settings = load_settings()
