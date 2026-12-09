"""FastAPI application entrypoint, startup initialization, and router wiring."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.database import init_db
from app.routers.logs import router as logs_router
from app.routers.stats import router as stats_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Ensure the SQLite database and schema exist before serving requests."""
    init_db()
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Lightweight liveness check."""
    return {"status": "ok"}


app.include_router(logs_router)
app.include_router(stats_router)
