"""Research API — experiment laboratory endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from quantos.agents.base import AgentContext
from quantos.agents.orchestrator import Orchestrator
from quantos.api.state import get_orchestrator
from quantos.db.repository import ResearchRepository
from quantos.db.session import get_db
from quantos.models.domain import Experiment, StrategyGenome
from quantos.research.experiments import ExperimentRunner

router = APIRouter()


class ExperimentRequest(BaseModel):
    strategy_name: str | None = None
    run_all: bool = False


class ExperimentSummary(BaseModel):
    id: str
    genome_name: str
    hypothesis: str
    status: str
    verdict: str
    lesson: str = ""
    sharpe_ratio: float | None = None
    max_drawdown: float | None = None
    report: str = ""


class BacktestReport(BaseModel):
    strategy: str
    template: str
    sharpe_ratio: float | None = None
    annualized_return: float | None = None
    max_drawdown: float | None = None
    turnover: float | None = None
    total_trades: int | None = None
    passed_gates: bool = False
    report: str = ""


@router.post("/experiments/run", response_model=list[ExperimentSummary])
async def run_experiments(
    request: ExperimentRequest,
    orch: Orchestrator = Depends(get_orchestrator),
    db: AsyncSession = Depends(get_db),
) -> list[ExperimentSummary]:
    """Run evidence-backed experiments on strategy genomes."""
    runner = ExperimentRunner()
    repo = ResearchRepository(db)
    context = AgentContext()
    genomes: list[StrategyGenome] = []

    for researcher in orch.researchers:
        genomes.extend(researcher.generate_hypotheses(context))

    if request.strategy_name:
        genomes = [g for g in genomes if g.name == request.strategy_name]
        if not genomes:
            raise HTTPException(404, f"Strategy '{request.strategy_name}' not found")

    if not request.run_all and not request.strategy_name:
        # Default: run backtestable strategies only
        from quantos.core.enums import BacktestTemplate

        genomes = [g for g in genomes if g.backtest_template != BacktestTemplate.NOT_BACKTESTABLE]

    summaries: list[ExperimentSummary] = []
    for genome in genomes:
        experiment = await runner.run_experiment(genome)
        await repo.save_experiment(experiment)
        memory = runner.experiment_to_memory(experiment)
        await repo.save_memory(memory)

        is_result = experiment.in_sample_result
        summaries.append(
            ExperimentSummary(
                id=str(experiment.id),
                genome_name=experiment.genome_name,
                hypothesis=experiment.hypothesis,
                status=experiment.status,
                verdict=experiment.verdict,
                lesson=experiment.lesson,
                sharpe_ratio=is_result.metrics.sharpe_ratio if is_result else None,
                max_drawdown=is_result.metrics.max_drawdown if is_result else None,
                report=is_result.report if is_result else "",
            )
        )

    return summaries


@router.get("/experiments", response_model=list[ExperimentSummary])
async def list_experiments(
    db: AsyncSession = Depends(get_db),
    limit: int = 20,
) -> list[ExperimentSummary]:
    repo = ResearchRepository(db)
    experiments = await repo.list_experiments(limit=limit)
    return [_to_summary(e) for e in experiments]


@router.get("/experiments/{experiment_id}", response_model=ExperimentSummary)
async def get_experiment(
    experiment_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> ExperimentSummary:
    repo = ResearchRepository(db)
    experiment = await repo.get_experiment(experiment_id)
    if not experiment:
        raise HTTPException(404, "Experiment not found")
    return _to_summary(experiment)


@router.post("/backtest/{strategy_name}", response_model=BacktestReport)
async def run_single_backtest(
    strategy_name: str,
    orch: Orchestrator = Depends(get_orchestrator),
) -> BacktestReport:
    """Run a single in-sample backtest and return the full report."""
    from quantos.research.backtest import BacktestEngine

    context = AgentContext()
    genome = None
    for researcher in orch.researchers:
        for g in researcher.generate_hypotheses(context):
            if g.name == strategy_name:
                genome = g
                break

    if not genome:
        raise HTTPException(404, f"Strategy '{strategy_name}' not found")

    engine = BacktestEngine()
    result = engine.run(genome, in_sample=True)

    return BacktestReport(
        strategy=genome.name,
        template=genome.backtest_template.value,
        sharpe_ratio=result.metrics.sharpe_ratio,
        annualized_return=result.metrics.annualized_return,
        max_drawdown=result.metrics.max_drawdown,
        turnover=result.metrics.turnover,
        total_trades=result.metrics.total_trades,
        passed_gates=result.passed_gates,
        report=result.report,
    )


@router.get("/memory")
async def list_research_memory(
    outcome: str | None = None,
    db: AsyncSession = Depends(get_db),
    limit: int = 20,
) -> list[dict]:
    repo = ResearchRepository(db)
    memories = await repo.list_memory(outcome=outcome, limit=limit)
    return [
        {
            "id": str(m.id),
            "summary": m.summary,
            "hypothesis": m.hypothesis,
            "outcome": m.outcome,
            "lesson": m.lesson,
            "evidence": m.evidence,
        }
        for m in memories
    ]


def _to_summary(experiment: Experiment) -> ExperimentSummary:
    is_result = experiment.in_sample_result
    return ExperimentSummary(
        id=str(experiment.id),
        genome_name=experiment.genome_name,
        hypothesis=experiment.hypothesis,
        status=experiment.status,
        verdict=experiment.verdict,
        lesson=experiment.lesson,
        sharpe_ratio=is_result.metrics.sharpe_ratio if is_result else None,
        max_drawdown=is_result.metrics.max_drawdown if is_result else None,
        report=is_result.report if is_result else "",
    )
