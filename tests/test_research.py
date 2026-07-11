"""Tests for QuantOS research laboratory."""

import numpy as np
import pandas as pd
import pytest

from quantos.core.enums import BacktestTemplate, StrategyCategory
from quantos.models.domain import StrategyGenome
from quantos.research.backtest import BacktestEngine
from quantos.research.strategies import generate_signals


@pytest.fixture
def synthetic_prices() -> pd.DataFrame:
    """Generate synthetic price data for unit tests."""
    dates = pd.date_range("2020-01-01", periods=500, freq="B")
    rng = np.random.default_rng(42)
    returns = rng.normal(0.0003, 0.01, len(dates))
    spy = 100 * np.cumprod(1 + returns)
    qqq = 80 * np.cumprod(1 + rng.normal(0.0004, 0.012, len(dates)))
    return pd.DataFrame({"SPY": spy, "QQQ": qqq}, index=dates)


@pytest.fixture
def ma_genome() -> StrategyGenome:
    return StrategyGenome(
        name="test_ma_trend",
        category=StrategyCategory.MOMENTUM,
        hypothesis="Test MA trend",
        symbols=["SPY"],
        backtest_template=BacktestTemplate.MA_TREND,
        parameters={"ma_window": 50},
    )


def test_generate_ma_signals(synthetic_prices, ma_genome):
    entries, exits, symbol = generate_signals(synthetic_prices, ma_genome)
    assert symbol == "SPY"
    assert len(entries) == len(synthetic_prices)
    assert entries.dtype == bool


def test_backtest_engine_with_synthetic_data(synthetic_prices, ma_genome, monkeypatch):
    """Test backtest engine using mocked data (no network)."""

    class MockData:
        def get_prices(self, symbols, start=None, end=None):
            return synthetic_prices

    engine = BacktestEngine()
    monkeypatch.setattr(engine, "_data", MockData())

    result = engine.run(ma_genome, in_sample=True)

    assert result.template == BacktestTemplate.MA_TREND
    assert result.metrics.sharpe_ratio is not None
    assert result.metrics.max_drawdown is not None
    assert result.metrics.total_trades is not None
    assert "Strategy: test_ma_trend" in result.report
    assert len(result.equity_curve_sample) > 0


def test_regime_analysis(synthetic_prices, ma_genome, monkeypatch):
    class MockData:
        def get_prices(self, symbols, start=None, end=None):
            return synthetic_prices

    engine = BacktestEngine()
    monkeypatch.setattr(engine, "_data", MockData())
    result = engine.run(ma_genome, in_sample=True)

    assert "bull" in result.regime_analysis or "bear" in result.regime_analysis


@pytest.mark.integration
@pytest.mark.asyncio
async def test_real_spy_backtest():
    """Integration test: real SPY data from yfinance."""
    genome = StrategyGenome(
        name="spy_200d_trend",
        category=StrategyCategory.MOMENTUM,
        hypothesis="SPY 200-day trend",
        symbols=["SPY"],
        backtest_template=BacktestTemplate.MA_TREND,
        parameters={"ma_window": 200},
    )

    engine = BacktestEngine()
    result = engine.run(genome, in_sample=True)

    assert result.metrics.sharpe_ratio is not None
    assert result.report.startswith("Strategy: spy_200d_trend")
    assert "CAGR" in result.report
    assert "Sharpe" in result.report


@pytest.mark.asyncio
async def test_experiment_runner_rejects_options():
    from quantos.research.experiments import ExperimentRunner

    genome = StrategyGenome(
        name="covered_call",
        category=StrategyCategory.OPTIONS,
        hypothesis="Sell covered calls",
        backtest_template=BacktestTemplate.NOT_BACKTESTABLE,
    )

    runner = ExperimentRunner()
    experiment = await runner.run_experiment(genome)

    assert experiment.verdict == "rejected"
    assert "specialized data" in experiment.lesson.lower() or "equity" in experiment.lesson.lower()
