"""Tests for v0.3 autonomous alpha discovery."""

import pytest

from quantos.core.enums import BacktestTemplate, StrategyCategory
from quantos.models.domain import MarketRegimeState, ResearchMemory, StrategyGenome
from quantos.research.bayesian_ranking import BayesianRanker
from quantos.research.embeddings import EmbeddingEngine, cosine_similarity
from quantos.research.llm_client import LLMClient, hypothesis_to_genome
from quantos.research.mutation_engine import MutationEngine


@pytest.fixture
def ma_genome() -> StrategyGenome:
    return StrategyGenome(
        name="spy_200d_trend",
        category=StrategyCategory.MOMENTUM,
        hypothesis="SPY 200-day trend following",
        symbols=["SPY"],
        backtest_template=BacktestTemplate.MA_TREND,
        parameters={"ma_window": 200},
    )


def test_bayesian_ranker_high_sharpe():
    ranker = BayesianRanker()
    edge = ranker.assess(observed_sharpe=1.2, sample_days=2520, num_trials=1)
    assert edge.probability_of_edge > 0.5
    assert edge.observed_sharpe == 1.2


def test_bayesian_ranker_penalizes_multiple_trials():
    ranker = BayesianRanker()
    single = ranker.assess(observed_sharpe=1.0, sample_days=2520, num_trials=1)
    many = ranker.assess(observed_sharpe=1.0, sample_days=2520, num_trials=50)
    assert many.probability_of_edge <= single.probability_of_edge


def test_embedding_similarity():
    engine = EmbeddingEngine()
    g1 = StrategyGenome(
        name="rsi_bounce",
        category=StrategyCategory.MEAN_REVERSION,
        hypothesis="Buy oversold stocks when RSI below 30",
        entry_rules=["RSI < 30"],
    )
    g2 = StrategyGenome(
        name="rsi_reversal",
        category=StrategyCategory.MEAN_REVERSION,
        hypothesis="Mean reversion on oversold RSI signals",
        entry_rules=["RSI oversold"],
    )
    g3 = StrategyGenome(
        name="trend_follow",
        category=StrategyCategory.MOMENTUM,
        hypothesis="Follow 200 day moving average trend",
        entry_rules=["Price > 200 MA"],
    )

    e1 = engine.embed_genome(g1).embedding
    e2 = engine.embed_genome(g2).embedding
    e3 = engine.embed_genome(g3).embedding

    assert cosine_similarity(e1, e2) > cosine_similarity(e1, e3)


def test_mutation_engine_generates_variants(ma_genome):
    engine = MutationEngine()
    mutations = engine.generate_mutations(ma_genome)
    assert len(mutations) >= 2
    assert any(m.mutation_type.value == "parameter" for m in mutations)


@pytest.mark.asyncio
async def test_rule_based_hypothesis_generation():
    client = LLMClient()
    regime = MarketRegimeState()
    regime.indicators = {"vix": 30}

    data = await client.generate_hypothesis(regime, {"vix": 30, "spy_momentum_20d": -0.02})
    genome = hypothesis_to_genome(data)

    assert genome.hypothesis
    assert genome.backtest_template != BacktestTemplate.NOT_BACKTESTABLE


@pytest.mark.asyncio
async def test_research_scientist_agent():
    from quantos.agents.base import AgentContext
    from quantos.research.scientist_agent import ResearchScientistAgent

    context = AgentContext()
    context.set("market_data", {"vix": 28, "spy_momentum_20d": -0.01})
    context.set("regime_state", MarketRegimeState())
    context.set("hypotheses_per_cycle", 1)
    context.set("research_memory", [])

    agent = ResearchScientistAgent()
    reports = await agent.run(context)

    assert len(reports) == 1
    assert reports[0].hypothesis
    assert reports[0].edge_assessment is not None


@pytest.mark.asyncio
async def test_memory_blocks_similar_failures():
    from quantos.agents.base import AgentContext
    from quantos.research.scientist_agent import ResearchScientistAgent

    memory = ResearchMemory(
        insight_type="experiment_result",
        summary="REJECTED: rsi bounce",
        hypothesis="Buy oversold tech when RSI below 30 after VIX spike",
        outcome="rejected",
        lesson="High volatility destroyed edge in bear markets",
    )

    context = AgentContext()
    context.set("market_data", {"vix": 30})
    context.set("regime_state", MarketRegimeState())
    context.set("hypotheses_per_cycle", 1)
    context.set("research_memory", [memory])

    agent = ResearchScientistAgent()
    reports = await agent.run(context)
    assert len(reports) == 1


@pytest.mark.asyncio
async def test_cro_agent_report():
    from quantos.agents.base import AgentContext
    from quantos.agents.cro import CROAgent

    context = AgentContext()
    context.set("strategies", [])
    context.set("research_reports", [])
    context.set("research_memory", [])

    cro = CROAgent()
    report = await cro.run(context)

    assert report.hypotheses_generated >= 0
    assert len(report.research_gaps) > 0
    assert len(report.recommendations) > 0
