"""Tests for v0.4 institutional research infrastructure."""

import pytest

from quantos.data.models import EquitySnapshot, MarketState, OptionsSnapshot, VolatilitySnapshot
from quantos.intelligence.regime_engine import RegimeEngine
from quantos.research.bayesian_ranking import BayesianRanker


@pytest.fixture
def risk_off_state() -> MarketState:
    return MarketState(
        equities={
            "SPY": EquitySnapshot(
                symbol="SPY", price=450, change_20d=-0.08, trend_200d=-0.05, realized_vol_20d=0.25
            ),
            "QQQ": EquitySnapshot(symbol="QQQ", price=380, change_20d=-0.10, trend_200d=-0.08),
        },
        options=OptionsSnapshot(vix=32.0, put_call_ratio=1.2),
        breadth={"pct_above_200d_ma": 0.2, "pct_positive_20d": 0.1},
    )


@pytest.fixture
def bull_state() -> MarketState:
    return MarketState(
        equities={
            "SPY": EquitySnapshot(
                symbol="SPY", price=550, change_20d=0.06, trend_200d=0.10, realized_vol_20d=0.12
            ),
            "QQQ": EquitySnapshot(symbol="QQQ", price=480, change_20d=0.08, trend_200d=0.12),
        },
        options=OptionsSnapshot(vix=14.0, put_call_ratio=0.8),
        breadth={"pct_above_200d_ma": 0.8, "pct_positive_20d": 0.75},
    )


def test_regime_engine_risk_off(risk_off_state):
    engine = RegimeEngine()
    intel = engine.analyze(risk_off_state)

    assert intel.regime.value in ("risk_off", "high_volatility", "bear_market")
    assert intel.confidence > 0.4
    assert len(intel.historical_analogs) > 0
    assert len(intel.recommended_strategies) > 0
    assert "spy_200d_trend" in intel.strategies_to_avoid or "dual_momentum" in intel.strategies_to_avoid


def test_regime_engine_bull(bull_state):
    engine = RegimeEngine()
    intel = engine.analyze(bull_state)

    assert intel.regime.value in ("bull_market", "risk_on", "low_volatility")
    assert "spy_200d_trend" in intel.recommended_strategies or "dual_momentum" in intel.recommended_strategies


def test_regime_intelligence_to_state(risk_off_state):
    intel = RegimeEngine().analyze(risk_off_state)
    state = intel.to_regime_state()
    assert state.regime == intel.regime
    assert state.narrative == intel.narrative


def test_bayesian_dsr_penalizes_many_trials():
    ranker = BayesianRanker()
    few = ranker.assess(1.2, sample_days=2520, num_trials=1)
    many = ranker.assess(1.2, sample_days=2520, num_trials=100)

    assert many.sharpe_significance_threshold > few.sharpe_significance_threshold
    assert many.deflated_sharpe < few.deflated_sharpe


def test_bayesian_pbo_detects_overfitting():
    ranker = BayesianRanker()
    good = ranker.assess(1.0, sample_days=2520, num_trials=5, oos_sharpe=0.8, walk_forward_rate=0.7)
    bad = ranker.assess(1.5, sample_days=2520, num_trials=50, oos_sharpe=-0.2, walk_forward_rate=0.2)

    assert bad.probability_backtest_overfitting > good.probability_backtest_overfitting
    assert bad.overfitting_risk > good.overfitting_risk


def test_market_state_flat_dict():
    state = MarketState(
        equities={"SPY": EquitySnapshot(symbol="SPY", price=500, change_20d=0.03, realized_vol_20d=0.15)},
        options=OptionsSnapshot(vix=22.0),
        volatility=VolatilitySnapshot(vix=22.0),
    )
    flat = state.to_flat_dict()
    assert flat["vix"] == 22.0
    assert flat["spy_momentum_20d"] == 0.03
    assert "volatility_regime" in flat
    assert "liquidity_regime" in flat


def test_bayesian_rejection_reasons():
    ranker = BayesianRanker()
    result = ranker.assess(
        1.0, sample_days=2520, num_trials=5, walk_forward_rate=0.3, total_trades=15, max_drawdown=0.3
    )
    assert "unstable_walk_forward" in result.rejection_reasons


@pytest.mark.asyncio
async def test_market_intelligence_with_override():
    from quantos.agents.base import AgentContext
    from quantos.agents.market_intelligence import MarketIntelligenceAgent

    context = AgentContext()
    context.set("market_data", {"vix": 35, "spy_momentum_20d": -0.08})

    agent = MarketIntelligenceAgent()
    intel = await agent.run(context)

    assert intel.regime.value in ("risk_off", "high_volatility", "bear_market")
    assert context.get("market_state") is not None
    assert len(intel.historical_analogs) > 0


def test_cosine_similarity_from_vector_store():
    from quantos.db.vector_store import cosine_similarity

    a = [1.0, 0.0, 0.0]
    b = [1.0, 0.0, 0.0]
    c = [0.0, 1.0, 0.0]
    assert cosine_similarity(a, b) == pytest.approx(1.0)
    assert cosine_similarity(a, c) == pytest.approx(0.0)
