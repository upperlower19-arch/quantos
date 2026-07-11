"""Discovery API — autonomous alpha discovery endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from quantos.agents.base import AgentContext
from quantos.agents.cro import CROAgent
from quantos.agents.orchestrator import Orchestrator
from quantos.api.state import get_orchestrator
from quantos.db.repository import ResearchRepository
from quantos.db.session import get_db
from quantos.models.domain import MarketRegimeState
from quantos.research.mutation_engine import MutationEngine
from quantos.research.scientist_agent import ResearchScientistAgent

router = APIRouter()


class DiscoveryRequest(BaseModel):
    market_data: dict = Field(default_factory=dict)
    hypotheses_per_cycle: int = 2


class ResearchReportSummary(BaseModel):
    id: str
    hypothesis: str
    strategy_name: str
    verdict: str
    sharpe_ratio: float | None = None
    probability_of_edge: float | None = None
    overfitting_risk: float | None = None
    confidence: str | None = None
    interpretation: str = ""
    suggested_mutations: list[str] = Field(default_factory=list)
    similar_failures: list[str] = Field(default_factory=list)


class CROReportResponse(BaseModel):
    period: str
    hypotheses_generated: int
    experiments_run: int
    strategies_survived: int
    strategies_rejected: int
    best_discovery: str
    best_sharpe: float | None = None
    research_gaps: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class EvolutionRequest(BaseModel):
    strategy_name: str
    generations: int = 2


@router.post("/discover", response_model=list[ResearchReportSummary])
async def run_discovery(
    request: DiscoveryRequest,
    orch: Orchestrator = Depends(get_orchestrator),
    db: AsyncSession = Depends(get_db),
) -> list[ResearchReportSummary]:
    """Run the autonomous research scientist discovery cycle."""
    context = AgentContext()
    context.set("market_data", request.market_data)
    context.set("hypotheses_per_cycle", request.hypotheses_per_cycle)
    context.set("research_memory", [])

    # Get regime assessment
    regime = await orch.market_intelligence.safe_run(context)
    if regime is None:
        regime = MarketRegimeState()
    context.set("regime_state", regime)

    scientist = ResearchScientistAgent()
    reports = await scientist.safe_run(context) or []

    repo = ResearchRepository(db)
    summaries = []
    for report in reports:
        if report.experiment:
            await repo.save_experiment(report.experiment)
        memory = None
        if report.experiment:
            from quantos.research.experiments import ExperimentRunner
            memory = ExperimentRunner().experiment_to_memory(report.experiment)
            from quantos.research.embeddings import EmbeddingEngine
            memory.embedding = EmbeddingEngine().embed_memory(memory)
            await repo.save_memory(memory)

        edge = report.edge_assessment
        summaries.append(
            ResearchReportSummary(
                id=str(report.id),
                hypothesis=report.hypothesis,
                strategy_name=report.genome.name,
                verdict=report.verdict,
                sharpe_ratio=edge.observed_sharpe if edge else None,
                probability_of_edge=edge.probability_of_edge if edge else None,
                overfitting_risk=edge.overfitting_risk if edge else None,
                confidence=edge.confidence.value if edge else None,
                interpretation=report.interpretation,
                suggested_mutations=report.suggested_mutations,
                similar_failures=report.similar_past_experiments,
            )
        )

    return summaries


@router.post("/evolve/{strategy_name}")
async def evolve_strategy(
    strategy_name: str,
    request: EvolutionRequest,
    orch: Orchestrator = Depends(get_orchestrator),
) -> dict:
    """Run evolutionary mutation search on a parent strategy."""
    context = AgentContext()
    genome = None
    for researcher in orch.researchers:
        for g in researcher.generate_hypotheses(context):
            if g.name == strategy_name:
                genome = g
                break

    if not genome:
        raise HTTPException(404, f"Strategy '{strategy_name}' not found")

    engine = MutationEngine()
    result = await engine.evolve(genome, generations=request.generations)

    return {
        "parent": result.parent_name,
        "generations": result.generations,
        "candidates_tested": result.candidates_tested,
        "best_strategy": result.best_genome.name if result.best_genome else None,
        "best_probability_of_edge": (
            result.best_edge.probability_of_edge if result.best_edge else None
        ),
        "survivors": [s.name for s in result.survivors],
        "lineage": result.lineage,
    }


@router.get("/cro/report", response_model=CROReportResponse)
async def get_cro_report(
    orch: Orchestrator = Depends(get_orchestrator),
) -> CROReportResponse:
    """Generate Chief Research Officer report."""
    context = AgentContext()
    context.set("market_data", {"vix": 20, "spy_momentum_20d": 0.02})
    await orch.market_intelligence.safe_run(context)

    for researcher in orch.researchers:
        await researcher.safe_run(context)

    scientist = ResearchScientistAgent()
    await scientist.safe_run(context)

    cro = CROAgent()
    report = await cro.safe_run(context)
    if not report:
        raise HTTPException(500, "CRO report generation failed")

    return CROReportResponse(
        period=report.period,
        hypotheses_generated=report.hypotheses_generated,
        experiments_run=report.experiments_run,
        strategies_survived=report.strategies_survived,
        strategies_rejected=report.strategies_rejected,
        best_discovery=report.best_discovery,
        best_sharpe=report.best_sharpe,
        research_gaps=report.research_gaps,
        recommendations=report.recommendations,
    )


@router.get("/memory/similar")
async def find_similar_strategies(
    hypothesis: str,
    db: AsyncSession = Depends(get_db),
    limit: int = 5,
) -> list[dict]:
    """Find similar past experiments by hypothesis text."""
    from quantos.research.embeddings import EmbeddingEngine

    repo = ResearchRepository(db)
    memories = await repo.list_memory(limit=100)

    engine = EmbeddingEngine()
    from quantos.models.domain import ResearchMemory

    query_mem = ResearchMemory(
        insight_type="query",
        summary=hypothesis,
        hypothesis=hypothesis,
    )
    query_emb = engine.embed_memory(query_mem)
    similar = engine.find_similar_memories(query_emb, memories, top_k=limit)

    return [
        {
            "summary": m.summary,
            "hypothesis": m.hypothesis,
            "outcome": m.outcome,
            "lesson": m.lesson,
            "similarity": round(sim, 3),
        }
        for m, sim in similar
    ]
