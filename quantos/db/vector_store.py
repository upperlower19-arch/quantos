"""Vector memory store — pgvector for PostgreSQL, cosine fallback for SQLite."""

from __future__ import annotations

import math
from uuid import uuid4

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from quantos.config import get_settings
from quantos.db.models import ResearchMemoryRecord, StrategyEmbeddingRecord
from quantos.models.domain import ResearchMemory, StrategyEmbedding
from quantos.research.embeddings import EMBEDDING_DIM

logger = structlog.get_logger()


class VectorMemoryStore:
    """Semantic research memory with native pgvector or Python cosine fallback."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._settings = get_settings()
        self._is_postgres = self._settings.is_postgres
        self.pgvector_enabled = False

    async def init_extension(self) -> bool:
        if not self._is_postgres:
            return False
        try:
            await self._session.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            result = await self._session.execute(
                text("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'vector')")
            )
            self.pgvector_enabled = bool(result.scalar())
            await self._session.commit()
            logger.info("pgvector_extension_ready", enabled=self.pgvector_enabled)
            return self.pgvector_enabled
        except Exception as exc:
            logger.warning("pgvector_extension_unavailable", error=str(exc))
            await self._session.rollback()
            self.pgvector_enabled = False
            return False

    async def store_embedding(self, embedding: StrategyEmbedding) -> StrategyEmbedding:
        record = StrategyEmbeddingRecord(
            id=str(uuid4()),
            strategy_id=str(embedding.strategy_id),
            genome_name=embedding.genome_name,
            embedding_json=embedding.embedding,
            category_vector=embedding.category_vector,
            hypothesis=embedding.hypothesis,
            outcome=embedding.outcome,
            market_conditions=embedding.market_conditions,
        )
        self._session.add(record)
        await self._session.flush()
        if self.pgvector_enabled:
            await self._sync_embedding_vec("strategy_embeddings", record.id, embedding.embedding)
        await self._session.commit()
        return embedding

    async def store_memory_embedding(self, memory: ResearchMemory) -> None:
        if not memory.embedding:
            return
        record_id = str(memory.id)
        result = await self._session.execute(
            select(ResearchMemoryRecord).where(ResearchMemoryRecord.id == record_id)
        )
        record = result.scalar_one_or_none()
        if record:
            record.embedding_json = memory.embedding
            if self.pgvector_enabled:
                await self._sync_embedding_vec("research_memory", record_id, memory.embedding)
            await self._session.commit()
            return

        emb_record = StrategyEmbeddingRecord(
            id=record_id,
            strategy_id=str(memory.strategy_id) if memory.strategy_id else "",
            genome_name=memory.metadata.get("genome_name", "unknown"),
            embedding_json=memory.embedding,
            hypothesis=memory.hypothesis,
            outcome=memory.outcome,
            market_conditions=memory.metadata.get("market_conditions", {}),
        )
        self._session.add(emb_record)
        await self._session.flush()
        if self.pgvector_enabled:
            await self._sync_embedding_vec("strategy_embeddings", record_id, memory.embedding)
        await self._session.commit()

    async def search_similar(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        outcome_filter: str | None = None,
    ) -> list[tuple[StrategyEmbeddingRecord, float]]:
        if self._settings.vector_memory_enabled and not self.pgvector_enabled:
            if not self._settings.allow_mock_data:
                from quantos.core.exceptions import CapabilityUnavailableError

                raise CapabilityUnavailableError(
                    "Vector memory requires pgvector. "
                    "Use PostgreSQL with pgvector or set QUANTOS_VECTOR_MEMORY_ENABLED=false."
                )

        if self.pgvector_enabled and query_embedding:
            return await self._search_pgvector(query_embedding, top_k, outcome_filter)

        result = await self._session.execute(
            select(StrategyEmbeddingRecord).order_by(StrategyEmbeddingRecord.created_at.desc()).limit(500)
        )
        records = list(result.scalars())
        if outcome_filter:
            records = [r for r in records if r.outcome == outcome_filter]

        scored = [
            (r, cosine_similarity(query_embedding, r.embedding_json or []))
            for r in records
            if r.embedding_json
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    async def search_memory_similar(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        outcome_filter: str | None = None,
    ) -> list[tuple[ResearchMemoryRecord, float]]:
        if self.pgvector_enabled and query_embedding:
            return await self._search_memory_pgvector(query_embedding, top_k, outcome_filter)

        result = await self._session.execute(
            select(ResearchMemoryRecord).order_by(ResearchMemoryRecord.created_at.desc()).limit(500)
        )
        records = list(result.scalars())
        if outcome_filter:
            records = [r for r in records if r.outcome == outcome_filter]

        scored = [
            (r, cosine_similarity(query_embedding, r.embedding_json or []))
            for r in records
            if r.embedding_json
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    async def search_by_hypothesis(
        self, hypothesis: str, embedding: list[float], top_k: int = 5
    ) -> list[dict]:
        similar = await self.search_similar(embedding, top_k=top_k)
        return [
            {
                "genome_name": r.genome_name,
                "hypothesis": r.hypothesis,
                "outcome": r.outcome,
                "similarity": round(sim, 3),
                "market_conditions": r.market_conditions,
            }
            for r, sim in similar
        ]

    async def _search_pgvector(
        self,
        query_embedding: list[float],
        top_k: int,
        outcome_filter: str | None,
    ) -> list[tuple[StrategyEmbeddingRecord, float]]:
        vec_literal = _to_pgvector_literal(query_embedding)
        outcome_clause = "AND outcome = :outcome" if outcome_filter else ""
        sql = text(f"""
            SELECT id, genome_name, hypothesis, outcome, market_conditions,
                   embedding_json, category_vector, strategy_id, created_at,
                   1 - (embedding_vec <=> :query_vec::vector) AS similarity
            FROM strategy_embeddings
            WHERE embedding_vec IS NOT NULL {outcome_clause}
            ORDER BY embedding_vec <=> :query_vec::vector
            LIMIT :top_k
        """)
        params: dict = {"query_vec": vec_literal, "top_k": top_k}
        if outcome_filter:
            params["outcome"] = outcome_filter

        result = await self._session.execute(sql, params)
        rows = result.fetchall()
        scored: list[tuple[StrategyEmbeddingRecord, float]] = []
        for row in rows:
            record = StrategyEmbeddingRecord(
                id=row.id,
                strategy_id=row.strategy_id,
                genome_name=row.genome_name,
                embedding_json=row.embedding_json or [],
                category_vector=row.category_vector or {},
                hypothesis=row.hypothesis or "",
                outcome=row.outcome or "",
                market_conditions=row.market_conditions or {},
                created_at=row.created_at,
            )
            scored.append((record, float(row.similarity)))
        return scored

    async def _search_memory_pgvector(
        self,
        query_embedding: list[float],
        top_k: int,
        outcome_filter: str | None,
    ) -> list[tuple[ResearchMemoryRecord, float]]:
        vec_literal = _to_pgvector_literal(query_embedding)
        outcome_clause = "AND outcome = :outcome" if outcome_filter else ""
        sql = text(f"""
            SELECT id, strategy_id, experiment_id, insight_type, summary,
                   hypothesis, outcome, lesson, evidence, metadata,
                   embedding_json, created_at,
                   1 - (embedding_vec <=> :query_vec::vector) AS similarity
            FROM research_memory
            WHERE embedding_vec IS NOT NULL {outcome_clause}
            ORDER BY embedding_vec <=> :query_vec::vector
            LIMIT :top_k
        """)
        params: dict = {"query_vec": vec_literal, "top_k": top_k}
        if outcome_filter:
            params["outcome"] = outcome_filter

        result = await self._session.execute(sql, params)
        rows = result.fetchall()
        scored: list[tuple[ResearchMemoryRecord, float]] = []
        for row in rows:
            record = ResearchMemoryRecord(
                id=row.id,
                strategy_id=row.strategy_id,
                experiment_id=row.experiment_id,
                insight_type=row.insight_type,
                summary=row.summary,
                hypothesis=row.hypothesis or "",
                outcome=row.outcome or "",
                lesson=row.lesson or "",
                evidence=row.evidence or [],
                metadata_=row.metadata or {},
                embedding_json=row.embedding_json,
                created_at=row.created_at,
            )
            scored.append((record, float(row.similarity)))
        return scored

    async def _sync_embedding_vec(self, table: str, record_id: str, embedding: list[float]) -> None:
        vec_literal = _to_pgvector_literal(embedding)
        await self._session.execute(
            text(f"UPDATE {table} SET embedding_vec = :vec::vector WHERE id = :id"),
            {"vec": vec_literal, "id": record_id},
        )


def _to_pgvector_literal(embedding: list[float]) -> str:
    padded = list(embedding[:EMBEDDING_DIM])
    while len(padded) < EMBEDDING_DIM:
        padded.append(0.0)
    return "[" + ",".join(f"{v:.6f}" for v in padded) + "]"


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = math.sqrt(sum(x * x for x in a))
    mag_b = math.sqrt(sum(x * x for x in b))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)
