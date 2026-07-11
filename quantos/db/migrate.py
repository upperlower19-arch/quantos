"""Database migration runner."""

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from quantos.config import get_settings
from quantos.db.models import Base

logger = structlog.get_logger()


async def run_migrations(engine: AsyncEngine) -> None:
    """Create tables and apply schema upgrades."""
    settings = get_settings()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        if settings.is_postgres:
            await _apply_postgres_upgrades(conn)

    logger.info("migrations_applied", backend="postgresql" if settings.is_postgres else "sqlite")


async def _apply_postgres_upgrades(conn) -> None:
    """Idempotent PostgreSQL-specific schema upgrades."""
    await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    # Add vector column to research_memory if missing
    await conn.execute(text("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_name = 'research_memory' AND column_name = 'embedding_vec'
            ) THEN
                ALTER TABLE research_memory ADD COLUMN embedding_vec vector(8);
            END IF;
        END $$;
    """))

    # HNSW index for fast similarity search
    await conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_research_memory_embedding_hnsw
        ON research_memory
        USING hnsw (embedding_vec vector_cosine_ops)
        WITH (m = 16, ef_construction = 64);
    """))

    # Same for strategy_embeddings table
    await conn.execute(text("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_name = 'strategy_embeddings' AND column_name = 'embedding_vec'
            ) THEN
                ALTER TABLE strategy_embeddings ADD COLUMN embedding_vec vector(8);
            END IF;
        END $$;
    """))

    await conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_strategy_embeddings_hnsw
        ON strategy_embeddings
        USING hnsw (embedding_vec vector_cosine_ops)
        WITH (m = 16, ef_construction = 64);
    """))

    logger.info("postgres_upgrades_applied")
