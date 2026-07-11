"""Database connection health and startup verification."""

from dataclasses import dataclass

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from quantos.config import Settings, get_settings

logger = structlog.get_logger()


@dataclass
class DatabaseStatus:
    connected: bool
    backend: str
    message: str
    pgvector_available: bool = False


async def verify_connection(engine: AsyncEngine, settings: Settings | None = None) -> DatabaseStatus:
    """Verify database connectivity at startup."""
    settings = settings or get_settings()
    backend = "postgresql" if settings.is_postgres else "sqlite"

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            pgvector = False
            if settings.is_postgres:
                result = await conn.execute(
                    text("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'vector')")
                )
                pgvector = bool(result.scalar())
        msg = f"Connected to {backend}"
        if settings.is_postgres:
            msg += f" (pgvector={'enabled' if pgvector else 'not installed'})"
        logger.info("database_connected", backend=backend, pgvector=pgvector)
        return DatabaseStatus(connected=True, backend=backend, message=msg, pgvector_available=pgvector)
    except Exception as exc:
        logger.error("database_connection_failed", backend=backend, error=str(exc))
        return DatabaseStatus(
            connected=False,
            backend=backend,
            message=f"Failed to connect to {backend}: {exc}",
        )


def format_connection_error(status: DatabaseStatus, settings: Settings) -> str:
    if status.connected:
        return status.message
    hints = []
    if settings.is_postgres:
        hints.append("Ensure PostgreSQL is running: docker compose up postgres -d")
        hints.append("Check QUANTOS_DATABASE_URL=postgresql+asyncpg://quantos:quantos@localhost:5432/quantos")
    else:
        hints.append("Using SQLite — set QUANTOS_DATABASE_URL for PostgreSQL in production")
    return f"{status.message}. Hints: {'; '.join(hints)}"
