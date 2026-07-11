"""Evolutionary strategy mutation engine — natural selection for trading ideas."""

from __future__ import annotations

import structlog

from quantos.config import Settings, get_settings
from quantos.core.enums import BacktestTemplate, MutationType
from quantos.models.domain import EdgeAssessment, EvolutionResult, MutationCandidate, StrategyGenome
from quantos.research.backtest import BacktestEngine
from quantos.research.bayesian_ranking import BayesianRanker

logger = structlog.get_logger()


class MutationEngine:
    """
    AlphaFold-style evolutionary search for trading strategies.

    Parent strategy → mutate → backtest → select survivors → repeat.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._engine = BacktestEngine(self._settings)
        self._ranker = BayesianRanker()

    def generate_mutations(
        self, parent: StrategyGenome, generation: int = 0
    ) -> list[MutationCandidate]:
        """Generate mutation candidates from a parent genome."""
        operators = {
            BacktestTemplate.MA_TREND: self._mutate_ma_trend,
            BacktestTemplate.DUAL_MOMENTUM: self._mutate_dual_momentum,
            BacktestTemplate.DONCHIAN_BREAKOUT: self._mutate_donchian,
            BacktestTemplate.RSI_MEAN_REVERSION: self._mutate_rsi,
            BacktestTemplate.VOL_REGIME_FADE: self._mutate_vol_regime,
            BacktestTemplate.PAIRS_SPREAD: self._mutate_pairs,
        }

        mutator = operators.get(parent.backtest_template)
        if not mutator:
            return []

        return mutator(parent, generation)

    async def evolve(
        self,
        parent: StrategyGenome,
        generations: int | None = None,
    ) -> EvolutionResult:
        """Run full evolutionary search from a parent strategy."""
        generations = generations or self._settings.mutation_generations
        candidates_tested = 0
        lineage: list[dict] = []
        current_pool = [parent]
        best_genome: StrategyGenome | None = None
        best_edge: EdgeAssessment | None = None
        survivors: list[StrategyGenome] = []

        for gen in range(generations):
            gen_candidates: list[tuple[StrategyGenome, EdgeAssessment, float]] = []

            for genome in current_pool:
                mutations = self.generate_mutations(genome, generation=gen)
                test_set = [genome] + [m.genome for m in mutations]

                for candidate in test_set:
                    if candidate.backtest_template.value == "not_backtestable":
                        continue

                    candidates_tested += 1
                    try:
                        is_result = self._engine.run(candidate, in_sample=True)
                        oos_result = self._engine.run(candidate, in_sample=False)
                        sharpe = is_result.metrics.sharpe_ratio or 0

                        edge = self._ranker.assess(
                            observed_sharpe=sharpe,
                            sample_days=252 * 10,
                            num_trials=candidates_tested,
                            oos_sharpe=oos_result.metrics.sharpe_ratio,
                        )

                        fitness = edge.probability_of_edge * (1 - edge.overfitting_risk)
                        gen_candidates.append((candidate, edge, fitness))

                        lineage.append({
                            "generation": gen,
                            "name": candidate.name,
                            "sharpe": sharpe,
                            "fitness": round(fitness, 3),
                            "prob_edge": edge.probability_of_edge,
                        })

                        if best_edge is None or fitness > (
                            best_edge.probability_of_edge * (1 - best_edge.overfitting_risk)
                        ):
                            best_genome = candidate
                            best_edge = edge

                    except Exception:
                        logger.warning("mutation_backtest_failed", strategy=candidate.name)

            # Select top survivors for next generation
            gen_candidates.sort(key=lambda x: x[2], reverse=True)
            top_n = max(1, self._settings.mutations_per_generation // 2)
            current_pool = [c[0] for c in gen_candidates[:top_n]]
            survivors = current_pool.copy()

            logger.info(
                "evolution_generation_complete",
                generation=gen,
                candidates=len(gen_candidates),
                best_fitness=gen_candidates[0][2] if gen_candidates else 0,
            )

        return EvolutionResult(
            parent_name=parent.name,
            generations=generations,
            candidates_tested=candidates_tested,
            survivors=survivors,
            best_genome=best_genome,
            best_edge=best_edge,
            lineage=lineage,
        )

    def _mutate_ma_trend(self, parent: StrategyGenome, generation: int) -> list[MutationCandidate]:
        window = parent.parameters.get("ma_window", 200)
        return [
            MutationCandidate(
                genome=parent.mutate({"ma_window": max(50, int(window * 0.75))}),
                mutation_type=MutationType.PARAMETER,
                parent_name=parent.name,
                generation=generation,
                description=f"Shorter MA: {window} → {int(window * 0.75)}",
            ),
            MutationCandidate(
                genome=parent.mutate({"ma_window": int(window * 1.25)}),
                mutation_type=MutationType.PARAMETER,
                parent_name=parent.name,
                generation=generation,
                description=f"Longer MA: {window} → {int(window * 1.25)}",
            ),
            MutationCandidate(
                genome=parent.model_copy(
                    update={
                        "id": parent.mutate({}).id,
                        "name": f"{parent.name}_qqq",
                        "symbols": ["QQQ"],
                        "parameters": parent.parameters,
                    }
                ),
                mutation_type=MutationType.ASSET,
                parent_name=parent.name,
                generation=generation,
                description="Apply to QQQ instead of SPY",
            ),
        ]

    def _mutate_dual_momentum(self, parent: StrategyGenome, generation: int) -> list[MutationCandidate]:
        lb = parent.parameters.get("lookback_months", 12)
        return [
            MutationCandidate(
                genome=parent.mutate({"lookback_months": max(3, lb - 3)}),
                mutation_type=MutationType.PARAMETER,
                parent_name=parent.name,
                generation=generation,
                description=f"Shorter lookback: {lb} → {lb - 3} months",
            ),
            MutationCandidate(
                genome=parent.mutate({"lookback_months": lb + 3}),
                mutation_type=MutationType.PARAMETER,
                parent_name=parent.name,
                generation=generation,
                description=f"Longer lookback: {lb} → {lb + 3} months",
            ),
        ]

    def _mutate_donchian(self, parent: StrategyGenome, generation: int) -> list[MutationCandidate]:
        ch = parent.parameters.get("channel_days", 20)
        return [
            MutationCandidate(
                genome=parent.mutate({"channel_days": max(10, ch - 5)}),
                mutation_type=MutationType.PARAMETER,
                parent_name=parent.name,
                generation=generation,
                description=f"Tighter channel: {ch} → {ch - 5} days",
            ),
            MutationCandidate(
                genome=parent.mutate({"channel_days": ch + 10}),
                mutation_type=MutationType.PARAMETER,
                parent_name=parent.name,
                generation=generation,
                description=f"Wider channel: {ch} → {ch + 10} days",
            ),
        ]

    def _mutate_rsi(self, parent: StrategyGenome, generation: int) -> list[MutationCandidate]:
        threshold = parent.parameters.get("oversold_threshold", 30)
        hold = parent.parameters.get("holding_days", 5)
        return [
            MutationCandidate(
                genome=parent.mutate({"oversold_threshold": max(20, threshold - 5)}),
                mutation_type=MutationType.PARAMETER,
                parent_name=parent.name,
                generation=generation,
                description=f"More aggressive entry: RSI < {threshold - 5}",
            ),
            MutationCandidate(
                genome=parent.mutate({"holding_days": hold + 5}),
                mutation_type=MutationType.PARAMETER,
                parent_name=parent.name,
                generation=generation,
                description=f"Longer hold: {hold} → {hold + 5} days",
            ),
            MutationCandidate(
                genome=parent.model_copy(
                    update={
                        "id": parent.mutate({}).id,
                        "name": f"{parent.name}_iwm",
                        "symbols": ["IWM"],
                        "parameters": parent.parameters,
                    }
                ),
                mutation_type=MutationType.ASSET,
                parent_name=parent.name,
                generation=generation,
                description="Apply RSI strategy to IWM (small caps)",
            ),
        ]

    def _mutate_vol_regime(self, parent: StrategyGenome, generation: int) -> list[MutationCandidate]:
        z = parent.parameters.get("z_entry", 2.0)
        return [
            MutationCandidate(
                genome=parent.mutate({"z_entry": z - 0.5}),
                mutation_type=MutationType.FILTER,
                parent_name=parent.name,
                generation=generation,
                description=f"Lower vol threshold: z={z - 0.5}",
            ),
            MutationCandidate(
                genome=parent.mutate({"z_entry": z + 0.5}),
                mutation_type=MutationType.FILTER,
                parent_name=parent.name,
                generation=generation,
                description=f"Higher vol threshold: z={z + 0.5}",
            ),
        ]

    def _mutate_pairs(self, parent: StrategyGenome, generation: int) -> list[MutationCandidate]:
        ez = parent.parameters.get("entry_z", 2.0)
        return [
            MutationCandidate(
                genome=parent.mutate({"entry_z": ez - 0.5}),
                mutation_type=MutationType.PARAMETER,
                parent_name=parent.name,
                generation=generation,
                description=f"Tighter entry: z={ez - 0.5}",
            ),
            MutationCandidate(
                genome=parent.model_copy(
                    update={
                        "id": parent.mutate({}).id,
                        "name": f"{parent.name}_iwm_spy",
                        "symbols": ["IWM", "SPY"],
                        "parameters": parent.parameters,
                    }
                ),
                mutation_type=MutationType.ASSET,
                parent_name=parent.name,
                generation=generation,
                description="Switch pair to IWM/SPY",
            ),
        ]
