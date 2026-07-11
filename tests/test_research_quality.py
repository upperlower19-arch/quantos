"""Tests for research quality — Bayesian ranking and rejection reasons."""

from quantos.core.enums import ConfidenceLevel, StrategyCategory
from quantos.research.bayesian_ranking import BayesianRanker


def test_deflated_sharpe_penalizes_trials_and_family():
    ranker = BayesianRanker()
    few = ranker.assess(1.2, sample_days=2520, num_trials=1)
    many = ranker.assess(
        1.2,
        sample_days=2520,
        num_trials=100,
        strategy_family=StrategyCategory.MOMENTUM,
    )

    assert many.sharpe_significance_threshold > few.sharpe_significance_threshold
    assert many.deflated_sharpe < few.deflated_sharpe


def test_pbo_detects_overfitting():
    ranker = BayesianRanker()
    good = ranker.assess(1.0, sample_days=2520, num_trials=5, oos_sharpe=0.8, walk_forward_rate=0.7)
    bad = ranker.assess(1.5, sample_days=2520, num_trials=50, oos_sharpe=-0.2, walk_forward_rate=0.2)

    assert bad.probability_backtest_overfitting > good.probability_backtest_overfitting
    assert bad.overfitting_risk > good.overfitting_risk


def test_rejection_reasons_insufficient_trades():
    ranker = BayesianRanker()
    assessment = ranker.assess(
        observed_sharpe=1.5,
        sample_days=2520,
        total_trades=10,
        max_drawdown=0.3,
        walk_forward_rate=0.3,
    )
    assert "insufficient_trades" in assessment.rejection_reasons
    assert "unstable_walk_forward" in assessment.rejection_reasons
    assert "excessive_drawdown" in assessment.rejection_reasons


def test_confidence_levels():
    ranker = BayesianRanker()
    high = ranker.assess(1.5, sample_days=3000, num_trials=2, oos_sharpe=1.2, walk_forward_rate=0.8)
    low = ranker.assess(0.5, sample_days=500, num_trials=80, oos_sharpe=-0.1, walk_forward_rate=0.2)

    assert high.confidence in (ConfidenceLevel.HIGH, ConfidenceLevel.MEDIUM)
    assert low.confidence == ConfidenceLevel.LOW


def test_edge_assessment_output_shape():
    ranker = BayesianRanker()
    result = ranker.assess(1.2, sample_days=2520, num_trials=10, oos_sharpe=0.9)

    assert result.observed_sharpe == 1.2
    assert isinstance(result.deflated_sharpe, float)
    assert isinstance(result.probability_backtest_overfitting, float)
    assert result.confidence in ConfidenceLevel
