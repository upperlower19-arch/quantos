"""Strategy API endpoints."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from quantos.agents.orchestrator import Orchestrator
from quantos.core.enums import StrategyCategory
from quantos.api.state import get_orchestrator

router = APIRouter()


class StrategySummary(BaseModel):
    name: str
    category: str
    hypothesis: str
    lifecycle: str
    sharpe_ratio: float | None = None
    allocation_pct: float = 0.0


@router.get("/", response_model=list[StrategySummary])
async def list_strategies(orch: Orchestrator = Depends(get_orchestrator)) -> list[StrategySummary]:
    """List seed strategies from all researchers."""
    from quantos.agents.base import AgentContext

    context = AgentContext()
    strategies = []

    for researcher in orch.researchers:
        genomes = researcher.generate_hypotheses(context)
        for g in genomes:
            strategies.append(
                StrategySummary(
                    name=g.name,
                    category=g.category.value,
                    hypothesis=g.hypothesis,
                    lifecycle="hypothesis",
                )
            )

    return strategies


@router.get("/categories")
async def list_categories() -> list[str]:
    return [c.value for c in StrategyCategory]
