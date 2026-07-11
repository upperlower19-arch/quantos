"""AI Chief Investment Officer Agent — autonomous portfolio allocator."""

from uuid import UUID

from quantos.agents.base import AgentContext, BaseAgent
from quantos.core.enums import AgentRole, MarketRegime, StrategyLifecycle
from quantos.core.events import AllocationDecisionEvent
from quantos.models.domain import AllocationScore, MarketRegimeState, StrategyState


class CIOAgent(BaseAgent[dict[str, float]]):
    """
    Decides which strategies receive capital, allocation amounts,
    reductions, and retirements based on risk-adjusted metrics.
    """

    role = AgentRole.CIO

    async def run(self, context: AgentContext) -> dict[str, float]:
        strategies: list[StrategyState] = context.get("strategies", [])
        regime_state: MarketRegimeState = context.get(
            "regime_state", MarketRegimeState()
        )
        risk_multiplier: float = context.get("risk_exposure_multiplier", 1.0)

        live_strategies = [
            s for s in strategies if s.is_live or s.lifecycle == StrategyLifecycle.SMALL_CAPITAL
        ]

        if not live_strategies:
            context.set("proposed_allocations", {})
            return {}

        scores = [self._score_strategy(s, regime_state) for s in live_strategies]
        scores = self._retire_poor_performers(scores, live_strategies, context)
        allocations = self._compute_allocations(scores, risk_multiplier)

        context.set("proposed_allocations", allocations)
        context.emit(
            AllocationDecisionEvent(
                source=self.role,
                allocations={str(k): v for k, v in allocations.items()},
                rationale=self._build_rationale(scores),
                regime=regime_state.regime,
            )
        )
        return allocations

    def _score_strategy(
        self, strategy: StrategyState, regime: MarketRegimeState
    ) -> AllocationScore:
        perf = strategy.performance
        sharpe = perf.sharpe_ratio or 0.0
        sortino = perf.sortino_ratio or sharpe
        max_dd = perf.max_drawdown or 0.0

        # Risk-adjusted score components
        return_score = min(1.0, max(0.0, (sharpe + sortino) / 4.0))
        risk_score = 1.0 - min(1.0, abs(max_dd) / 0.3)
        confidence = strategy.confidence_score

        # Alpha decay penalty
        decay_penalty = min(0.5, strategy.alpha_decay_rate * 2)
        return_score = max(0.0, return_score - decay_penalty)

        # Regime compatibility
        regime_fit = 0.5
        if regime.active_regimes:
            compatible = set(strategy.genome.regime_compatibility)
            active = set(regime.active_regimes)
            if compatible and active:
                overlap = len(compatible & active) / len(active)
                regime_fit = 0.3 + 0.7 * overlap

        composite = (
            0.35 * return_score + 0.25 * risk_score + 0.20 * confidence + 0.20 * regime_fit
        )

        return AllocationScore(
            strategy_id=strategy.id,
            allocation_pct=composite,
            risk_score=1.0 - risk_score,
            confidence_score=confidence,
            regime_fit=regime_fit,
            expected_return=perf.annualized_return,
            rationale=f"Sharpe={sharpe:.2f}, regime_fit={regime_fit:.2f}",
        )

    def _retire_poor_performers(
        self,
        scores: list[AllocationScore],
        strategies: list[StrategyState],
        context: AgentContext,
    ) -> list[AllocationScore]:
        """Flag strategies for retirement based on sustained underperformance."""
        strategy_map = {s.id: s for s in strategies}
        surviving: list[AllocationScore] = []

        for score in scores:
            strategy = strategy_map.get(score.strategy_id)
            if strategy is None:
                continue

            sharpe = strategy.performance.sharpe_ratio
            if sharpe is not None and sharpe < -0.5 and strategy.alpha_decay_rate > 0.1:
                strategy.lifecycle = StrategyLifecycle.RETIRED
                strategy.retirement_reason = "Sustained negative Sharpe with alpha decay"
                self._log.info(
                    "strategy_retired",
                    strategy_id=str(strategy.id),
                    reason=strategy.retirement_reason,
                )
                continue

            surviving.append(score)

        context.set("strategies", list(strategy_map.values()))
        return surviving

    def _compute_allocations(
        self, scores: list[AllocationScore], risk_multiplier: float
    ) -> dict[UUID, float]:
        if not scores:
            return {}

        total_score = sum(s.allocation_pct for s in scores)
        if total_score <= 0:
            equal_weight = risk_multiplier / len(scores)
            return {s.strategy_id: equal_weight / len(scores) for s in scores}

        raw = {s.strategy_id: (s.allocation_pct / total_score) * risk_multiplier for s in scores}

        # Normalize to sum <= risk_multiplier
        total = sum(raw.values())
        if total > risk_multiplier:
            scale = risk_multiplier / total
            raw = {k: v * scale for k, v in raw.items()}

        return raw

    def _build_rationale(self, scores: list[AllocationScore]) -> str:
        if not scores:
            return "No live strategies to allocate."
        top = sorted(scores, key=lambda s: s.allocation_pct, reverse=True)[:3]
        parts = [f"{s.strategy_id}: {s.allocation_pct:.1%} ({s.rationale})" for s in top]
        return "Top allocations: " + "; ".join(parts)
