"""Research pipeline — strategy validation gates."""

from quantos.config import Settings, get_settings
from quantos.core.enums import StrategyLifecycle, ValidationStage
from quantos.models.domain import StrategyState, ValidationResult
from quantos.research.validation import StrategyValidator


class ResearchPipeline:
    """
    Every strategy must pass through:

    Idea → Hypothesis → Historical Testing → Out-of-Sample →
    Risk Analysis → Paper Trading → Small Capital → Live
    """

    STAGE_ORDER = [
        StrategyLifecycle.HYPOTHESIS,
        StrategyLifecycle.BACKTESTING,
        StrategyLifecycle.OUT_OF_SAMPLE,
        StrategyLifecycle.RISK_ANALYSIS,
        StrategyLifecycle.PAPER_TRADING,
    ]

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._validator = StrategyValidator(self._settings)

    async def validate_batch(self, strategies: list[StrategyState]) -> list[StrategyState]:
        """Run validation pipeline on all promotable strategies."""
        for strategy in strategies:
            if strategy.is_promotable:
                await self.validate_strategy(strategy)
        return strategies

    async def validate_strategy(self, strategy: StrategyState) -> StrategyState:
        """Advance a strategy through validation gates."""
        current_idx = self._current_stage_index(strategy.lifecycle)

        for stage in self.STAGE_ORDER[current_idx:]:
            result = await self._run_stage(strategy, stage)
            strategy.validation_results.append(result)

            if result.passed:
                strategy.lifecycle = stage
                if stage == StrategyLifecycle.PAPER_TRADING:
                    strategy.confidence_score = min(1.0, strategy.confidence_score + 0.3)
            else:
                strategy.lifecycle = StrategyLifecycle.REJECTED
                strategy.retirement_reason = result.details
                break

        return strategy

    def _current_stage_index(self, lifecycle: StrategyLifecycle) -> int:
        try:
            return self.STAGE_ORDER.index(lifecycle)
        except ValueError:
            return 0

    async def _run_stage(
        self, strategy: StrategyState, stage: StrategyLifecycle
    ) -> ValidationResult:
        stage_map = {
            StrategyLifecycle.BACKTESTING: ValidationStage.IN_SAMPLE,
            StrategyLifecycle.OUT_OF_SAMPLE: ValidationStage.OUT_OF_SAMPLE,
            StrategyLifecycle.RISK_ANALYSIS: ValidationStage.STRESS_TEST,
            StrategyLifecycle.PAPER_TRADING: ValidationStage.WALK_FORWARD,
        }

        validation_stage = stage_map.get(stage, ValidationStage.IN_SAMPLE)
        return await self._validator.validate(strategy, validation_stage)
