"""Research Scientist Agent — autonomous hypothesis discovery and experimentation."""

from __future__ import annotations

import structlog

from quantos.agents.base import AgentContext, BaseAgent
from quantos.config import Settings, get_settings
from quantos.core.enums import AgentRole, BacktestTemplate
from quantos.models.domain import MarketRegimeState, ResearchMemory, ResearchReport
from quantos.research.bayesian_ranking import BayesianRanker
from quantos.research.embeddings import EmbeddingEngine
from quantos.research.experiments import ExperimentRunner
from quantos.research.llm_client import LLMClient, hypothesis_to_genome
from quantos.research.mutation_engine import MutationEngine

logger = structlog.get_logger()


class ResearchScientistAgent(BaseAgent[list[ResearchReport]]):
    """
    Autonomous research scientist that:
    1. Observes market conditions
    2. Generates hypotheses (LLM or rule-based)
    3. Checks research memory for similar failures
    4. Creates StrategyGenome
    5. Runs experiments
    6. Interprets results with Bayesian ranking
    7. Suggests mutations for promising strategies
    """

    role = AgentRole.RESEARCH_SCIENTIST

    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__()
        self._settings = settings or get_settings()
        self._llm = LLMClient(self._settings)
        self._experiments = ExperimentRunner(self._settings)
        self._ranker = BayesianRanker()
        self._embeddings = EmbeddingEngine()
        self._mutations = MutationEngine(self._settings)

    async def run(self, context: AgentContext) -> list[ResearchReport]:
        regime: MarketRegimeState = context.get("regime_state", MarketRegimeState())
        regime_intel = context.get("regime_intelligence")
        market_data: dict = context.get("market_data", {})
        market_state = context.get("market_state")
        memories: list[ResearchMemory] = context.get("research_memory", [])
        num_hypotheses = context.get("hypotheses_per_cycle", 2)

        # Enrich market data with full state if available
        if market_state and hasattr(market_state, "to_flat_dict"):
            market_data = {**market_state.to_flat_dict(), **market_data}

        reports: list[ResearchReport] = []
        memory_context = self._build_memory_context(memories)

        for i in range(num_hypotheses):
            report = await self._research_cycle(regime, market_data, memories, memory_context)
            reports.append(report)

            # Store new memory
            if report.experiment:
                memory = self._experiments.experiment_to_memory(report.experiment)
                memory.embedding = self._embeddings.embed_memory(memory)
                memories.append(memory)

        context.set("research_reports", reports)
        context.set("research_memory", memories)
        return reports

    async def _research_cycle(
        self,
        regime: MarketRegimeState,
        market_data: dict,
        memories: list[ResearchMemory],
        memory_context: list[str],
    ) -> ResearchReport:
        # Step 1: Generate hypothesis
        hypothesis_data = await self._llm.generate_hypothesis(regime, market_data, memory_context)
        genome = hypothesis_to_genome(hypothesis_data)

        # Step 2: Check memory for similar failures
        query_emb = self._embeddings.embed_genome(genome).embedding
        similar = self._embeddings.find_similar_memories(query_emb, memories, top_k=3)
        similar_summaries = [
            f"{m.summary} (similarity={sim:.2f}, lesson: {m.lesson})"
            for m, sim in similar
            if m.outcome == "rejected"
        ]

        if similar_summaries and not self._settings.has_llm:
            # Rule-based: skip if very similar failure exists
            top_sim = similar[0][1] if similar else 0
            if top_sim > 0.85:
                return ResearchReport(
                    hypothesis=genome.hypothesis,
                    genome=genome,
                    interpretation=f"Skipped: similar hypothesis failed previously. {similar[0][0].lesson}",
                    similar_past_experiments=similar_summaries,
                    agent_reasoning="Memory gate blocked duplicate failure pattern",
                    verdict="skipped",
                )

        # Step 3: Run experiment
        experiment = await self._experiments.run_experiment(genome)

        # Step 4: Bayesian edge assessment
        edge = self._ranker.rank_experiment(
            experiment, num_trials=len(memories) + 1, strategy_family=genome.category
        )
        experiment.edge_assessment = edge
        experiment.rejection_reasons = edge.rejection_reasons

        # Step 5: Interpret results
        is_result = experiment.in_sample_result
        interpretation = await self._llm.interpret_results(
            genome,
            is_result.metrics.sharpe_ratio or 0 if is_result else 0,
            is_result.metrics.max_drawdown or 0 if is_result else 0,
            is_result.regime_analysis if is_result else {},
            is_result.failure_analysis if is_result else "",
        )

        # Step 6: Suggest mutations if promising
        suggested_mutations: list[str] = []
        if (
            experiment.verdict == "accepted"
            or edge.probability_of_edge >= self._settings.min_edge_probability
        ):
            mutations = self._mutations.generate_mutations(genome)
            suggested_mutations = [m.description for m in mutations[:4]]

        reasoning = (
            f"Generated hypothesis from regime={regime.regime.value}. "
            f"Experiment verdict={experiment.verdict}. "
            f"P(edge)={edge.probability_of_edge:.0%}, confidence={edge.confidence.value}. "
            f"Similar past: {len(similar_summaries)} failures found."
        )

        logger.info(
            "research_cycle_complete",
            strategy=genome.name,
            verdict=experiment.verdict,
            prob_edge=edge.probability_of_edge,
        )

        return ResearchReport(
            hypothesis=genome.hypothesis,
            genome=genome,
            experiment=experiment,
            edge_assessment=edge,
            interpretation=interpretation,
            similar_past_experiments=similar_summaries,
            suggested_mutations=suggested_mutations,
            agent_reasoning=reasoning,
            verdict=experiment.verdict,
        )

    def _build_memory_context(self, memories: list[ResearchMemory]) -> list[str]:
        return [
            f"[{m.outcome}] {m.hypothesis[:80]}... → {m.lesson}"
            for m in memories[-10:]
            if m.lesson
        ]
