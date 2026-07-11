"""AI Options Portfolio Manager — manages 10-20 options strategies."""

from quantos.core.enums import OptionsStrategyType, StrategyLifecycle
from quantos.models.domain import AllocationScore, MarketRegimeState, StrategyState


class OptionsPortfolioManager:
    """
    Manages a diversified portfolio of 10-20 options strategies across:
    - Income (covered calls, cash-secured puts)
    - Directional (bull/bear spreads)
    - Volatility (calendar spreads, vol strategies)
    - Protection (tail-risk hedges)
    """

    TARGET_MIN = 10
    TARGET_MAX = 20

    INCOME_TYPES = {OptionsStrategyType.COVERED_CALL, OptionsStrategyType.CASH_SECURED_PUT}
    DIRECTIONAL_TYPES = {OptionsStrategyType.BULL_CALL_SPREAD, OptionsStrategyType.BEAR_PUT_SPREAD}
    VOLATILITY_TYPES = {OptionsStrategyType.CALENDAR_SPREAD, OptionsStrategyType.VOLATILITY_STRATEGY}
    PROTECTION_TYPES = {OptionsStrategyType.TAIL_HEDGE}

    def score_options_strategy(
        self, strategy: StrategyState, regime: MarketRegimeState
    ) -> AllocationScore:
        """Score an options strategy for portfolio inclusion."""
        perf = strategy.performance
        sharpe = perf.sharpe_ratio or 0.0
        max_dd = abs(perf.max_drawdown or 0.0)

        return_score = min(1.0, max(0.0, sharpe / 2.0))
        risk_score = 1.0 - min(1.0, max_dd / 0.2)
        confidence = strategy.confidence_score

        regime_fit = self._regime_fit(strategy, regime)
        composite = 0.30 * return_score + 0.30 * risk_score + 0.20 * confidence + 0.20 * regime_fit

        return AllocationScore(
            strategy_id=strategy.id,
            allocation_pct=composite,
            risk_score=1.0 - risk_score,
            confidence_score=confidence,
            regime_fit=regime_fit,
            expected_return=perf.annualized_return,
            rationale=f"Options score: Sharpe={sharpe:.2f}, regime_fit={regime_fit:.2f}",
        )

    def balance_portfolio(
        self, strategies: list[StrategyState], regime: MarketRegimeState
    ) -> dict[str, float]:
        """Balance options portfolio across income, directional, vol, and protection buckets."""
        live = [s for s in strategies if s.is_live and s.genome.options_type is not None]
        if not live:
            return {}

        buckets: dict[str, list[StrategyState]] = {
            "income": [],
            "directional": [],
            "volatility": [],
            "protection": [],
        }

        for s in live:
            bucket = self._classify(s)
            buckets[bucket].append(s)

        # Target allocation: 40% income, 25% directional, 25% vol, 10% protection
        bucket_weights = {"income": 0.40, "directional": 0.25, "volatility": 0.25, "protection": 0.10}
        allocations: dict[str, float] = {}

        for bucket_name, weight in bucket_weights.items():
            bucket_strategies = buckets[bucket_name]
            if not bucket_strategies:
                continue

            scores = [self.score_options_strategy(s, regime) for s in bucket_strategies]
            total = sum(sc.allocation_pct for sc in scores) or 1.0

            for score in scores:
                allocations[str(score.strategy_id)] = (score.allocation_pct / total) * weight

        return allocations

    def should_retire(self, strategy: StrategyState) -> tuple[bool, str]:
        """Determine if an options strategy should be reduced or retired."""
        if strategy.lifecycle == StrategyLifecycle.RETIRED:
            return True, "Already retired"

        sharpe = strategy.performance.sharpe_ratio
        if sharpe is not None and sharpe < 0:
            return True, f"Negative Sharpe ratio: {sharpe:.2f}"

        if strategy.alpha_decay_rate > 0.3:
            return True, f"Alpha decay rate too high: {strategy.alpha_decay_rate:.2f}"

        max_dd = strategy.performance.max_drawdown
        if max_dd is not None and abs(max_dd) > 0.25:
            return True, f"Max drawdown exceeded: {max_dd:.2%}"

        return False, ""

    def _classify(self, strategy: StrategyState) -> str:
        opt_type = strategy.genome.options_type
        if opt_type in self.INCOME_TYPES:
            return "income"
        if opt_type in self.DIRECTIONAL_TYPES:
            return "directional"
        if opt_type in self.VOLATILITY_TYPES:
            return "volatility"
        if opt_type in self.PROTECTION_TYPES:
            return "protection"
        return "income"

    def _regime_fit(self, strategy: StrategyState, regime: MarketRegimeState) -> float:
        if not regime.active_regimes or not strategy.genome.regime_compatibility:
            return 0.5
        compatible = set(strategy.genome.regime_compatibility)
        active = set(regime.active_regimes)
        overlap = len(compatible & active)
        return 0.3 + 0.7 * (overlap / max(len(active), 1))
