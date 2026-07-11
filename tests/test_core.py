"""Tests for QuantOS core components."""

import pytest

from quantos.agents.orchestrator import Orchestrator
from quantos.agents.risk_governor import RiskGovernorAgent
from quantos.core.enums import MarketRegime, RiskVerdict
from quantos.models.domain import MarketRegimeState, PortfolioState
from quantos.risk.metrics import max_drawdown, sharpe_ratio
import numpy as np


@pytest.fixture
def orchestrator():
    return Orchestrator()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_cycle(orchestrator):
    result = await orchestrator.run_cycle(
        market_data={"vix": 18.0, "spy_momentum_20d": 0.05, "put_call_ratio": 0.9}
    )
    assert result.cycle_id
    assert result.completed_at is not None
    assert result.regime_state is not None
    assert len(result.events) > 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_market_intelligence_bull_regime(orchestrator):
    result = await orchestrator.run_cycle(
        market_data={"vix": 14.0, "spy_momentum_20d": 0.06, "put_call_ratio": 0.8, "credit_spread": -0.2}
    )
    assert result.regime_state is not None
    assert MarketRegime.BULL_MARKET in result.regime_state.active_regimes


@pytest.mark.asyncio
async def test_kill_switch_blocks_execution(orchestrator):
    orchestrator.risk_governor.activate_kill_switch("test")
    result = await orchestrator.run_cycle()
    assert result.risk_assessment is not None
    assert result.risk_assessment.verdict == RiskVerdict.KILL_SWITCH
    orchestrator.risk_governor.deactivate_kill_switch()


@pytest.mark.asyncio
async def test_risk_governor_daily_loss():
    agent = RiskGovernorAgent()
    from quantos.agents.base import AgentContext

    context = AgentContext()
    context.set("portfolio", PortfolioState(total_value=1_000_000, daily_pnl=-25_000))
    assessment = await agent.run(context)
    assert assessment.exposure_multiplier < 1.0


def test_sharpe_ratio():
    returns = np.random.normal(0.001, 0.02, 252)
    sharpe = sharpe_ratio(returns)
    assert isinstance(sharpe, float)


def test_max_drawdown():
    equity = np.array([100, 110, 105, 90, 95, 100])
    mdd = max_drawdown(equity)
    assert mdd < 0
