"""Learning and Evolution Agent — continuous improvement engine."""

from quantos.agents.base import AgentContext, BaseAgent
from quantos.core.enums import AgentRole
from quantos.core.events import LearningInsightEvent, TradeExecutedEvent
from quantos.models.domain import ResearchMemory, StrategyState


class LearningAgent(BaseAgent[list[ResearchMemory]]):
    """
    Analyzes trade outcomes, maintains strategy genomes, performance history,
    failure database, and research memory.
    """

    role = AgentRole.LEARNING

    def __init__(self) -> None:
        super().__init__()
        self._memory: list[ResearchMemory] = []
        self._failure_db: list[ResearchMemory] = []

    @property
    def memory(self) -> list[ResearchMemory]:
        return list(self._memory)

    @property
    def failures(self) -> list[ResearchMemory]:
        return list(self._failure_db)

    async def run(self, context: AgentContext) -> list[ResearchMemory]:
        events = context.events
        strategies: list[StrategyState] = context.get("strategies", [])
        new_insights: list[ResearchMemory] = []

        trade_events = [e for e in events if isinstance(e, TradeExecutedEvent)]
        for trade in trade_events:
            insight = self._analyze_trade(trade, strategies)
            if insight:
                new_insights.append(insight)
                self._memory.append(insight)
                context.emit(
                    LearningInsightEvent(
                        source=self.role,
                        strategy_id=trade.strategy_id,
                        insight_type=insight.insight_type,
                        summary=insight.summary,
                        metadata=insight.metadata,
                    )
                )

        # Detect alpha decay across live strategies
        for strategy in strategies:
            if strategy.is_live:
                decay_insight = self._check_alpha_decay(strategy)
                if decay_insight:
                    new_insights.append(decay_insight)
                    self._memory.append(decay_insight)

        context.set("research_memory", self._memory)
        context.set("failure_database", self._failure_db)
        return new_insights

    def _analyze_trade(
        self, trade: TradeExecutedEvent, strategies: list[StrategyState]
    ) -> ResearchMemory | None:
        strategy = next((s for s in strategies if s.id == trade.strategy_id), None)
        if strategy is None:
            return None

        return ResearchMemory(
            strategy_id=trade.strategy_id,
            insight_type="trade_execution",
            summary=(
                f"Executed {trade.side} {trade.quantity} {trade.symbol} "
                f"at {trade.fill_price:.2f} (slippage: {trade.slippage_bps:.1f}bps)"
            ),
            metadata={
                "symbol": trade.symbol,
                "side": trade.side,
                "fill_price": trade.fill_price,
                "slippage_bps": trade.slippage_bps,
                "hypothesis": strategy.genome.hypothesis,
            },
        )

    def _check_alpha_decay(self, strategy: StrategyState) -> ResearchMemory | None:
        sharpe = strategy.performance.sharpe_ratio
        if sharpe is not None and sharpe < 0.5:
            strategy.alpha_decay_rate = min(1.0, strategy.alpha_decay_rate + 0.05)
            if strategy.alpha_decay_rate > 0.2:
                failure = ResearchMemory(
                    strategy_id=strategy.id,
                    insight_type="alpha_decay_warning",
                    summary=(
                        f"Strategy '{strategy.genome.name}' showing alpha decay "
                        f"(Sharpe={sharpe:.2f}, decay_rate={strategy.alpha_decay_rate:.2f})"
                    ),
                    metadata={"sharpe": sharpe, "decay_rate": strategy.alpha_decay_rate},
                )
                self._failure_db.append(failure)
                return failure
        return None
