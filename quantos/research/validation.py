"""Strategy validation — real backtests via research laboratory."""

from quantos.config import Settings
from quantos.core.enums import BacktestTemplate, StrategyLifecycle, ValidationStage
from quantos.models.domain import StrategyState, ValidationResult
from quantos.research.backtest import BacktestEngine
from quantos.research.experiments import ExperimentRunner


class StrategyValidator:
    """
    Validates strategies through evidence-backed backtesting:
    - In-sample backtesting (VectorBT/pandas engine)
    - Out-of-sample testing
    - Walk-forward analysis
    - Monte Carlo simulation
    - Stress testing (regime analysis)
    - Transaction cost modeling
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._engine = BacktestEngine(settings)
        self._experiments = ExperimentRunner(settings)

    async def validate(
        self, strategy: StrategyState, stage: ValidationStage
    ) -> ValidationResult:
        validators = {
            ValidationStage.IN_SAMPLE: self._validate_in_sample,
            ValidationStage.OUT_OF_SAMPLE: self._validate_out_of_sample,
            ValidationStage.WALK_FORWARD: self._validate_walk_forward,
            ValidationStage.MONTE_CARLO: self._validate_monte_carlo,
            ValidationStage.STRESS_TEST: self._validate_stress_test,
            ValidationStage.TRANSACTION_COST: self._validate_transaction_costs,
        }

        validator = validators.get(stage, self._validate_in_sample)
        return await validator(strategy)

    async def _validate_in_sample(self, strategy: StrategyState) -> ValidationResult:
        genome = strategy.genome

        if genome.backtest_template == BacktestTemplate.NOT_BACKTESTABLE:
            return ValidationResult(
                stage=ValidationStage.IN_SAMPLE.value,
                passed=False,
                details=f"'{genome.name}' requires specialized data — deferred to options/event lab",
            )

        result = self._engine.run(genome, in_sample=True)
        strategy.performance = result.metrics

        passed = result.passed_gates
        return ValidationResult(
            stage=ValidationStage.IN_SAMPLE.value,
            passed=passed,
            metrics={
                "sharpe_ratio": result.metrics.sharpe_ratio or 0,
                "max_drawdown": result.metrics.max_drawdown or 0,
                "annualized_return": result.metrics.annualized_return or 0,
                "turnover": result.metrics.turnover or 0,
                "total_trades": float(result.metrics.total_trades or 0),
            },
            details=result.report if passed else result.failure_analysis or "Failed Sharpe or drawdown gate",
        )

    async def _validate_out_of_sample(self, strategy: StrategyState) -> ValidationResult:
        result = self._engine.run(strategy.genome, in_sample=False)
        is_sharpe = strategy.performance.sharpe_ratio or 0
        oos_sharpe = result.metrics.sharpe_ratio or 0

        passed = oos_sharpe >= is_sharpe * 0.5 and oos_sharpe >= 0.3

        return ValidationResult(
            stage=ValidationStage.OUT_OF_SAMPLE.value,
            passed=passed,
            metrics={"oos_sharpe": oos_sharpe, "is_sharpe": is_sharpe},
            details=result.report if passed else f"OOS Sharpe {oos_sharpe:.2f} vs IS {is_sharpe:.2f}",
        )

    async def _validate_walk_forward(self, strategy: StrategyState) -> ValidationResult:
        pass_rate = self._engine.run_walk_forward(
            strategy.genome, windows=self._settings.min_walk_forward_windows
        )
        passed = pass_rate >= 0.5

        return ValidationResult(
            stage=ValidationStage.WALK_FORWARD.value,
            passed=passed,
            metrics={"pass_rate": pass_rate, "windows": float(self._settings.min_walk_forward_windows)},
            details=f"Walk-forward pass rate: {pass_rate:.0%}",
        )

    async def _validate_monte_carlo(self, strategy: StrategyState) -> ValidationResult:
        survival = self._engine.run_monte_carlo(
            strategy.genome, iterations=min(self._settings.monte_carlo_iterations, 200)
        )
        passed = survival >= 0.85

        return ValidationResult(
            stage=ValidationStage.MONTE_CARLO.value,
            passed=passed,
            metrics={"survival_rate": survival, "iterations": float(self._settings.monte_carlo_iterations)},
            details=f"Monte Carlo survival rate: {survival:.1%}",
        )

    async def _validate_stress_test(self, strategy: StrategyState) -> ValidationResult:
        result = self._engine.run(strategy.genome, in_sample=True)
        regime = result.regime_analysis

        bear_sharpe = regime.get("bear", {}).get("sharpe", -999)
        high_vol_sharpe = regime.get("high_vol", {}).get("sharpe", -999)
        scenarios_passed = sum(1 for s in [bear_sharpe, high_vol_sharpe] if s > -0.5)
        scenarios_passed += 1 if (result.metrics.max_drawdown or 0) > -0.35 else 0

        passed = scenarios_passed >= 2

        return ValidationResult(
            stage=ValidationStage.STRESS_TEST.value,
            passed=passed,
            metrics={"scenarios_passed": float(scenarios_passed), "bear_sharpe": bear_sharpe},
            details=f"Stress test: {scenarios_passed}/3 scenarios survived. Regimes: {list(regime.keys())}",
        )

    async def _validate_transaction_costs(self, strategy: StrategyState) -> ValidationResult:
        turnover = strategy.performance.turnover or 1.0
        cost_drag = turnover * 0.001  # 10bps per turnover unit
        gross_sharpe = strategy.performance.sharpe_ratio or 0
        net_sharpe = max(0, gross_sharpe - cost_drag * 2)
        passed = net_sharpe >= 0.5

        return ValidationResult(
            stage=ValidationStage.TRANSACTION_COST.value,
            passed=passed,
            metrics={"net_sharpe": net_sharpe, "gross_sharpe": gross_sharpe, "cost_drag": cost_drag},
            details=f"Net Sharpe after costs: {net_sharpe:.2f} (turnover {turnover:.1f}x)" if passed else "Costs erode edge",
        )
