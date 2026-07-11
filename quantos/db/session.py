"""Database session management and migrations."""

from collections.abc import AsyncGenerator

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from quantos.config import get_settings
from quantos.db.connection import DatabaseStatus, format_connection_error, verify_connection
from quantos.db.models import Base

logger = structlog.get_logger()

_engine = None
_session_factory = None
_db_status: DatabaseStatus | None = None


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            echo=settings.debug,
            pool_pre_ping=True,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
        )
    return _engine


def reset_engine() -> None:
    """Reset engine — used in tests when database URL changes."""
    global _engine, _session_factory, _db_status
    _engine = None
    _session_factory = None
    _db_status = None


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


def get_database_status() -> DatabaseStatus | None:
    return _db_status


async def init_db(*, fail_on_error: bool = True) -> DatabaseStatus:
    """Initialize database: verify connection, run migrations, enable pgvector."""
    global _db_status
    settings = get_settings()
    engine = get_engine()

    _db_status = await verify_connection(engine, settings)
    if not _db_status.connected:
        msg = format_connection_error(_db_status, settings)
        if fail_on_error and settings.is_production:
            raise RuntimeError(msg)
        logger.warning("database_init_degraded", message=msg)
        return _db_status

    from quantos.db.migrate import run_migrations

    await run_migrations(engine)

    if settings.is_postgres:
        factory = get_session_factory()
        async with factory() as session:
            from quantos.db.vector_store import VectorMemoryStore

            store = VectorMemoryStore(session)
            await store.init_extension()
            _db_status.pgvector_available = store.pgvector_enabled

        if settings.vector_memory_enabled and not _db_status.pgvector_available:
            msg = "pgvector extension required but not available"
            if fail_on_error:
                raise RuntimeError(msg)
            logger.warning("pgvector_unavailable", message=msg)

    logger.info(
        "database_initialized",
        backend=_db_status.backend,
        pgvector=_db_status.pgvector_available,
    )
    return _db_status


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    factory = get_session_factory()
    async with factory() as session:
        yield session
