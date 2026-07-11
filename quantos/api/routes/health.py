"""Health check endpoints."""

from fastapi import APIRouter

from quantos import __version__
from quantos.config import get_settings
from quantos.db.session import get_database_status

router = APIRouter()


@router.get("/health")
async def health_check() -> dict:
    settings = get_settings()
    db_status = get_database_status()
    return {
        "status": "healthy",
        "version": __version__,
        "system": "QuantOS",
        "database": {
            "backend": db_status.backend if db_status else "unknown",
            "connected": db_status.connected if db_status else False,
            "pgvector": db_status.pgvector_available if db_status else False,
        },
        "environment": settings.env,
    }


@router.get("/ready")
async def readiness_check() -> dict:
    settings = get_settings()
    db_status = get_database_status()
    ready = db_status is not None and db_status.connected
    if settings.is_production and not ready:
        return {"status": "not_ready", "reason": db_status.message if db_status else "database unavailable"}
    return {
        "status": "ready",
        "agents": 10,
        "mode": "autonomous",
        "database": db_status.backend if db_status else "unknown",
    }
