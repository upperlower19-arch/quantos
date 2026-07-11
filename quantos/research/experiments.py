"""Experiment runner — hypothesis → backtest → verdict → memory."""

from datetime import datetime, timezone
from uuid import UUID

import structlog

from quantos.config import Settings, get_settings
from quantos.core.enums import BacktestTemplate, ExperimentStatus
from quantos.models.domain import Experiment, ResearchMemory, StrategyGenome, StrategyState
from quantos.research.backtest import BacktestEngine

logger = structlog.get_logger()


class ExperimentRunner:
    """Runs the full research experiment lifecycle for a strategy genome."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._engine = BacktestEngine(self._settings)

    async def run_experiment(self, genome: StrategyGenome) -> Experiment:
        experiment = Experiment(
            strategy_id=genome.id,
            genome_name=genome.name,
            hypothesis=genome.hypothesis,
            status=ExperimentStatus.RUNNING.value,
        )

        if genome.backtest_template == BacktestTemplate.NOT_BACKTESTABLE:
            experiment.status = ExperimentStatus.REJECTED.value
            experiment.verdict = "rejected"
            experiment.lesson = (
                f"'{genome.name}' requires specialized data ({genome.asset_class.value}). "
                "Cannot validate with equity data alone."
            )
            experiment.completed_at = datetime.now(timezone.utc)
            return experiment

        logger.info("experiment_start", strategy=genome.name, template=genome.backtest_template.value)

        # In-sample backtest
        is_result = self._engine.run(genome, in_sample=True)
        experiment.in_sample_result = is_result

        if not is_result.passed_gates:
            experiment.status = ExperimentStatus.REJECTED.value
            experiment.verdict = "rejected"
            experiment.lesson = is_result.failure_analysis or "Failed in-sample validation gates"
            experiment.completed_at = datetime.now(timezone.utc)
            return experiment

        # Out-of-sample backtest
        oos_result = self._engine.run(genome, in_sample=False)
        experiment.out_of_sample_result = oos_result

        is_sharpe = is_result.metrics.sharpe_ratio or 0
        oos_sharpe = oos_result.metrics.sharpe_ratio or 0
        oos_passed = oos_sharpe >= is_sharpe * 0.5 and oos_sharpe >= 0.3

        if not oos_passed:
            experiment.status = ExperimentStatus.REJECTED.value
            experiment.verdict = "rejected"
            experiment.lesson = (
                f"OOS Sharpe ({oos_sharpe:.2f}) degraded too severely from "
                f"in-sample ({is_sharpe:.2f})"
            )
            experiment.completed_at = datetime.now(timezone.utc)
            return experiment

        # Walk-forward and Monte Carlo
        experiment.walk_forward_pass_rate = self._engine.run_walk_forward(genome)
        experiment.monte_carlo_survival = self._engine.run_monte_carlo(
            genome, iterations=min(self._settings.monte_carlo_iterations, 200)
        )

        wf_passed = (experiment.walk_forward_pass_rate or 0) >= 0.5
        mc_passed = (experiment.monte_carlo_survival or 0) >= 0.85

        if wf_passed and mc_passed:
            experiment.status = ExperimentStatus.COMPLETED.value
            experiment.verdict = "accepted"
            experiment.lesson = "Strategy passed all validation gates with evidence"
        else:
            experiment.status = ExperimentStatus.REJECTED.value
            experiment.verdict = "rejected"
            reasons = []
            if not wf_passed:
                reasons.append(f"walk-forward pass rate {experiment.walk_forward_pass_rate:.0%}")
            if not mc_passed:
                reasons.append(f"Monte Carlo survival {experiment.monte_carlo_survival:.0%}")
            experiment.lesson = f"Failed robustness: {', '.join(reasons)}"

        experiment.completed_at = datetime.now(timezone.utc)
        logger.info(
            "experiment_complete",
            strategy=genome.name,
            verdict=experiment.verdict,
            is_sharpe=is_sharpe,
            oos_sharpe=oos_sharpe,
        )
        return experiment

    def experiment_to_memory(self, experiment: Experiment) -> ResearchMemory:
        """Convert experiment outcome into research memory for future agents."""
        is_result = experiment.in_sample_result
        outcome = experiment.verdict

        if outcome == "accepted":
            summary = (
                f"ACCEPTED: {experiment.genome_name} — "
                f"Sharpe {is_result.metrics.sharpe_ratio:.2f}, "
                f"MaxDD {is_result.metrics.max_drawdown:.1%}"
                if is_result and is_result.metrics.sharpe_ratio
                else f"ACCEPTED: {experiment.genome_name}"
            )
            lesson = experiment.lesson
        else:
            summary = f"REJECTED: {experiment.genome_name} — {experiment.lesson}"
            lesson = is_result.failure_analysis if is_result else experiment.lesson

        evidence = []
        if is_result and is_result.regime_analysis:
            for regime, stats in is_result.regime_analysis.items():
                evidence.append(f"{regime}: Sharpe={stats.get('sharpe', 'N/A')}")

        return ResearchMemory(
            strategy_id=experiment.strategy_id,
            experiment_id=experiment.id,
            insight_type="experiment_result",
            summary=summary,
            hypothesis=experiment.hypothesis,
            outcome=outcome,
            lesson=lesson,
            evidence=evidence,
            metadata={
                "genome_name": experiment.genome_name,
                "walk_forward": experiment.walk_forward_pass_rate,
                "monte_carlo": experiment.monte_carlo_survival,
            },
        )

    def apply_experiment_to_strategy(
        self, strategy: StrategyState, experiment: Experiment
    ) -> StrategyState:
        """Update strategy state from experiment results."""
        if experiment.in_sample_result:
            strategy.performance = experiment.in_sample_result.metrics

        if experiment.verdict == "accepted":
            strategy.lifecycle = strategy.lifecycle  # pipeline handles promotion
            strategy.confidence_score = min(1.0, 0.5 + (experiment.in_sample_result.metrics.sharpe_ratio or 0) * 0.2)
        elif experiment.verdict == "rejected":
            from quantos.core.enums import StrategyLifecycle

            strategy.lifecycle = StrategyLifecycle.REJECTED
            strategy.retirement_reason = experiment.lesson

        return strategy
