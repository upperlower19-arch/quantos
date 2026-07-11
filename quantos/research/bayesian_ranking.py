"""Bayesian experiment ranking — institutional-grade edge assessment."""

import math

from quantos.core.enums import ConfidenceLevel, StrategyCategory
from quantos.models.domain import BacktestResult, EdgeAssessment, Experiment


class BayesianRanker:
    """
    Assesses probability that observed performance reflects a real edge.

    Methods:
    - Deflated Sharpe Ratio (Bailey & Lopez de Prado, 2014)
    - Probability of Backtest Overfitting (PBO, simplified CSCV)
    - Multiple testing adjustment by trials and strategy family
    """

    EULER_GAMMA = 0.5772156649

    FAMILY_CORRELATION = {
        StrategyCategory.MOMENTUM: 0.6,
        StrategyCategory.MEAN_REVERSION: 0.5,
        StrategyCategory.VOLATILITY: 0.4,
        StrategyCategory.STAT_ARB: 0.55,
        StrategyCategory.OPTIONS: 0.45,
        StrategyCategory.EVENT: 0.35,
        StrategyCategory.RELATIVE_VALUE: 0.5,
    }

    def assess(
        self,
        observed_sharpe: float,
        sample_days: int,
        num_trials: int = 1,
        oos_sharpe: float | None = None,
        walk_forward_rate: float | None = None,
        skew: float = 0.0,
        kurtosis: float = 3.0,
        strategy_family: StrategyCategory | None = None,
        total_trades: int | None = None,
        max_drawdown: float | None = None,
        regime_dependence: float | None = None,
    ) -> EdgeAssessment:
        years = max(sample_days / 252, 0.5)
        n = max(sample_days, 30)

        family_corr = self.FAMILY_CORRELATION.get(strategy_family, 0.5) if strategy_family else 0.5
        effective_trials = self._effective_trials(num_trials, family_corr)

        sr_star = self._expected_max_sharpe(effective_trials, years, skew, kurtosis)
        deflated = observed_sharpe - sr_star

        se = self._sharpe_standard_error(observed_sharpe, n, skew, kurtosis)
        z = observed_sharpe / se if se > 0 else 0
        prob_edge = self._normal_cdf(z) if observed_sharpe > 0 else max(0.01, self._normal_cdf(z))

        pbo = self._estimate_pbo(
            observed_sharpe, oos_sharpe, walk_forward_rate, effective_trials, walk_forward_rate
        )

        overfitting = min(0.95, pbo)
        if oos_sharpe is not None and observed_sharpe > 0:
            degradation = max(0, 1 - oos_sharpe / observed_sharpe)
            overfitting = min(0.95, max(overfitting, degradation))

        selection_penalty = 1 - 0.03 * math.log1p(effective_trials) * (1 + family_corr)
        prob_edge *= max(0.15, selection_penalty)
        prob_edge *= 1 - pbo * 0.5
        prob_edge = min(0.99, max(0.01, prob_edge))

        confidence = self._confidence_level(prob_edge, overfitting, deflated)
        rejection_reasons = self._rejection_reasons(
            observed_sharpe=observed_sharpe,
            deflated=deflated,
            oos_sharpe=oos_sharpe,
            walk_forward_rate=walk_forward_rate,
            total_trades=total_trades,
            max_drawdown=max_drawdown,
            regime_dependence=regime_dependence,
            pbo=pbo,
        )

        return EdgeAssessment(
            observed_sharpe=round(observed_sharpe, 3),
            deflated_sharpe=round(deflated, 3),
            probability_of_edge=round(prob_edge, 3),
            overfitting_risk=round(overfitting, 3),
            probability_backtest_overfitting=round(pbo, 3),
            confidence=confidence,
            sample_years=round(years, 1),
            num_trials_adjustment=float(effective_trials),
            sharpe_significance_threshold=round(sr_star, 3),
            rejection_reasons=rejection_reasons,
            rationale=self._build_rationale(
                observed_sharpe, deflated, sr_star, prob_edge, pbo, overfitting, confidence
            ),
        )

    def rank_experiment(
        self,
        experiment: Experiment,
        num_trials: int = 1,
        strategy_family: StrategyCategory | None = None,
    ) -> EdgeAssessment:
        is_result = experiment.in_sample_result
        oos_result = experiment.out_of_sample_result

        if not is_result or is_result.metrics.sharpe_ratio is None:
            return EdgeAssessment(
                rationale="Insufficient data for edge assessment",
                rejection_reasons=["insufficient_data"],
            )

        sample_days = self._estimate_sample_days(is_result)
        regime_dep = self._regime_dependence(is_result)

        return self.assess(
            observed_sharpe=is_result.metrics.sharpe_ratio,
            sample_days=sample_days,
            num_trials=num_trials,
            oos_sharpe=oos_result.metrics.sharpe_ratio if oos_result else None,
            walk_forward_rate=experiment.walk_forward_pass_rate,
            strategy_family=strategy_family,
            total_trades=is_result.metrics.total_trades,
            max_drawdown=is_result.metrics.max_drawdown,
            regime_dependence=regime_dep,
        )

    def _effective_trials(self, num_trials: int, family_corr: float) -> float:
        """Adjust trial count for correlated strategy family searches."""
        if num_trials <= 1:
            return 1.0
        return num_trials * (1 - 0.5 * family_corr)

    def _estimate_sample_days(self, result: BacktestResult) -> int:
        if result.start_date and result.end_date:
            try:
                from datetime import datetime

                start = datetime.fromisoformat(result.start_date[:10])
                end = datetime.fromisoformat(result.end_date[:10])
                return max(252, (end - start).days)
            except ValueError:
                pass
        return 252 * 10

    def _regime_dependence(self, result: BacktestResult) -> float | None:
        analysis = result.regime_analysis or {}
        if not analysis:
            return None
        sharpes = [v for v in analysis.values() if isinstance(v, (int, float))]
        if len(sharpes) < 2:
            return None
        mean = sum(sharpes) / len(sharpes)
        if mean == 0:
            return 1.0
        variance = sum((s - mean) ** 2 for s in sharpes) / len(sharpes)
        return min(1.0, math.sqrt(variance) / abs(mean))

    def _expected_max_sharpe(
        self, num_trials: float, years: float, skew: float, kurtosis: float
    ) -> float:
        if num_trials <= 1:
            return 0.0

        n = max(num_trials, 2)
        e_max = (
            (1 - self.EULER_GAMMA) * self._inv_norm_cdf(1 - 1 / n)
            + self.EULER_GAMMA * self._inv_norm_cdf(1 - 1 / (n * math.e))
        )
        sr_star = e_max / math.sqrt(years)
        sr_star *= 1 + (skew / 6) * sr_star - ((kurtosis - 3) / 24) * sr_star**2
        return max(0, sr_star)

    def _sharpe_standard_error(
        self, sharpe: float, n: int, skew: float, kurtosis: float
    ) -> float:
        if n <= 1:
            return 1.0
        base = math.sqrt(
            (1 + 0.5 * sharpe**2 - skew * sharpe + ((kurtosis - 3) / 4) * sharpe**2) / n
        )
        return max(base, 1e-6)

    def _estimate_pbo(
        self,
        is_sharpe: float,
        oos_sharpe: float | None,
        walk_forward_rate: float | None,
        num_trials: float,
        cscv_pass_rate: float | None = None,
    ) -> float:
        pbo = 0.08 + 0.025 * math.log1p(num_trials)

        if oos_sharpe is not None and is_sharpe > 0:
            rank_degradation = 1 - (oos_sharpe / is_sharpe)
            if oos_sharpe < 0:
                pbo = max(pbo, 0.75)
            elif rank_degradation > 0.7:
                pbo = max(pbo, 0.6)
            elif rank_degradation > 0.5:
                pbo = max(pbo, 0.45)
            elif rank_degradation > 0.3:
                pbo = max(pbo, 0.3)

        if walk_forward_rate is not None:
            pbo = max(pbo, 1 - walk_forward_rate)

        if cscv_pass_rate is not None:
            pbo = max(pbo, 1 - cscv_pass_rate)

        return min(0.95, pbo)

    def _rejection_reasons(
        self,
        *,
        observed_sharpe: float,
        deflated: float,
        oos_sharpe: float | None,
        walk_forward_rate: float | None,
        total_trades: int | None,
        max_drawdown: float | None,
        regime_dependence: float | None,
        pbo: float,
    ) -> list[str]:
        reasons: list[str] = []
        if total_trades is not None and total_trades < 30:
            reasons.append("insufficient_trades")
        if walk_forward_rate is not None and walk_forward_rate < 0.5:
            reasons.append("unstable_walk_forward")
        if regime_dependence is not None and regime_dependence > 0.8:
            reasons.append("high_regime_dependence")
        if max_drawdown is not None and max_drawdown > 0.25:
            reasons.append("excessive_drawdown")
        if deflated <= 0:
            reasons.append("deflated_sharpe_below_threshold")
        if oos_sharpe is not None and observed_sharpe > 0 and oos_sharpe < observed_sharpe * 0.3:
            reasons.append("severe_oos_degradation")
        if pbo >= 0.5:
            reasons.append("high_backtest_overfitting_risk")
        return reasons

    def _confidence_level(
        self, prob: float, overfitting: float, deflated: float
    ) -> ConfidenceLevel:
        adjusted = prob * (1 - overfitting)
        if deflated > 0.3 and adjusted >= 0.7:
            return ConfidenceLevel.HIGH
        if deflated > 0 and adjusted >= 0.45:
            return ConfidenceLevel.MEDIUM
        return ConfidenceLevel.LOW

    def _build_rationale(
        self,
        sharpe: float,
        deflated: float,
        sr_star: float,
        prob: float,
        pbo: float,
        overfit: float,
        conf: ConfidenceLevel,
    ) -> str:
        return (
            f"Sharpe {sharpe:.2f} vs significance threshold {sr_star:.2f} "
            f"(deflated {deflated:.2f}). "
            f"P(edge)={prob:.0%}, PBO={pbo:.0%}, overfitting={overfit:.0%}. "
            f"Confidence: {conf.value}."
        )

    @staticmethod
    def _normal_cdf(x: float) -> float:
        return 0.5 * (1 + math.erf(x / math.sqrt(2)))

    @staticmethod
    def _inv_norm_cdf(p: float) -> float:
        if p <= 0:
            return -4.0
        if p >= 1:
            return 4.0
        if p < 0.5:
            return -BayesianRanker._inv_norm_cdf(1 - p)
        t = math.sqrt(-2 * math.log(1 - p))
        c0, c1, c2 = 2.515517, 0.802853, 0.010328
        d1, d2, d3 = 1.432788, 0.189269, 0.001308
        return t - (c0 + c1 * t + c2 * t**2) / (1 + d1 * t + d2 * t**2 + d3 * t**3)
