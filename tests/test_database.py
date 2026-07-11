"""Tests for database persistence, migrations, and pgvector memory."""

from uuid import uuid4

import pytest
from sqlalchemy import select

from quantos.config import clear_settings_cache
from quantos.db.market_repository import MarketRepository
from quantos.db.models import ResearchMemoryRecord
from quantos.db.repository import ResearchRepository
from quantos.db.session import get_session_factory, init_db, reset_engine
from quantos.db.vector_store import VectorMemoryStore, cosine_similarity
from quantos.data.models import EquitySnapshot, MarketState, OptionsSnapshot, VolatilitySnapshot
from quantos.core.enums import StrategyCategory
from quantos.models.domain import Experiment, ResearchMemory, StrategyGenome
from quantos.research.embeddings import EmbeddingEngine


@pytest.fixture
async def sqlite_db(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    url = f"sqlite+aiosqlite:///{db_path}"
    monkeypatch.setenv("QUANTOS_DATABASE_URL", url)
    clear_settings_cache()
    reset_engine()
    status = await init_db(fail_on_error=False)
    yield status
    reset_engine()
    clear_settings_cache()


@pytest.mark.asyncio
async def test_sqlite_connection_and_migration(sqlite_db):
    assert sqlite_db.connected
    assert sqlite_db.backend == "sqlite"


@pytest.mark.asyncio
async def test_experiment_persistence(sqlite_db):
    factory = get_session_factory()
    async with factory() as session:
        repo = ResearchRepository(session)
        experiment = Experiment(
            strategy_id=uuid4(),
            genome_name="test_momentum",
            hypothesis="Momentum works in bull markets",
            status="completed",
            verdict="accepted",
            lesson="Edge confirmed",
        )
        await repo.save_experiment(experiment)

    async with factory() as session:
        repo = ResearchRepository(session)
        loaded = await repo.get_experiment(experiment.id)
        assert loaded is not None
        assert loaded.genome_name == "test_momentum"
        assert loaded.verdict == "accepted"


@pytest.mark.asyncio
async def test_experiment_survives_restart(sqlite_db, monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    url = f"sqlite+aiosqlite:///{db_path}"
    exp_id = uuid4()
    strategy_id = uuid4()

    factory = get_session_factory()
    async with factory() as session:
        repo = ResearchRepository(session)
        await repo.save_experiment(
            Experiment(
                id=exp_id,
                strategy_id=strategy_id,
                genome_name="persist_test",
                hypothesis="Persistence test",
                status="completed",
                verdict="rejected",
            )
        )

    reset_engine()
    clear_settings_cache()
    monkeypatch.setenv("QUANTOS_DATABASE_URL", url)
    await init_db(fail_on_error=False)

    factory2 = get_session_factory()
    async with factory2() as session:
        repo = ResearchRepository(session)
        loaded = await repo.get_experiment(exp_id)
        assert loaded is not None
        assert loaded.genome_name == "persist_test"


@pytest.mark.asyncio
async def test_memory_vector_insert_and_search(sqlite_db):
    engine = EmbeddingEngine()
    genome = StrategyGenome(
        name="test_momentum",
        category=StrategyCategory.MOMENTUM,
        hypothesis="Buy momentum in bull markets",
        signals=["20d return > 0"],
    )
    genome_emb = engine.embed_genome(genome)

    factory = get_session_factory()
    async with factory() as session:
        store = VectorMemoryStore(session)
        await store.init_extension()
        await store.store_embedding(genome_emb)

        results = await store.search_similar(genome_emb.embedding, top_k=3)
        assert len(results) >= 1
        assert results[0][1] == pytest.approx(1.0, abs=0.01)


@pytest.mark.asyncio
async def test_research_memory_with_embedding(sqlite_db):
    engine = EmbeddingEngine()
    memory = ResearchMemory(
        insight_type="experiment_result",
        summary="Momentum failed in high vol",
        hypothesis="Buy breakouts",
        outcome="rejected",
        lesson="Avoid in crisis regimes",
    )
    memory.embedding = engine.embed_memory(memory)

    factory = get_session_factory()
    async with factory() as session:
        repo = ResearchRepository(session)
        await repo.save_memory(memory)

    async with factory() as session:
        result = await session.execute(select(ResearchMemoryRecord))
        records = list(result.scalars())
        assert len(records) == 1
        assert records[0].embedding_json is not None


@pytest.mark.asyncio
async def test_market_state_snapshot_persistence(sqlite_db):
    state = MarketState(
        equities={"SPY": EquitySnapshot(symbol="SPY", price=500, change_20d=0.02)},
        volatility=VolatilitySnapshot(vix=18.0),
        options=OptionsSnapshot(vix=18.0),
    )

    factory = get_session_factory()
    async with factory() as session:
        repo = MarketRepository(session)
        state_id = await repo.save_market_state(state)
        assert state_id

        records = await repo.list_market_states(limit=5)
        assert len(records) == 1
        assert records[0].vix == pytest.approx(18.0)


def test_cosine_similarity_unit():
    assert cosine_similarity([1, 0, 0], [1, 0, 0]) == pytest.approx(1.0)
    assert cosine_similarity([1, 0, 0], [0, 1, 0]) == pytest.approx(0.0)
