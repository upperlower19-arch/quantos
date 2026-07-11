"""Portfolio API endpoints."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from quantos.agents.orchestrator import Orchestrator
from quantos.api.state import get_orchestrator
from quantos.portfolio.options_manager import OptionsPortfolioManager

router = APIRouter()


class PortfolioOverview(BaseModel):
    total_value: float = 1_000_000.0
    cash: float = 200_000.0
    invested: float = 800_000.0
    daily_pnl: float = 0.0
    current_drawdown: float = 0.0
    strategy_count: int = 0
    options_allocation: dict[str, float] = Field(default_factory=dict)


@router.get("/overview", response_model=PortfolioOverview)
async def portfolio_overview(orch: Orchestrator = Depends(get_orchestrator)) -> PortfolioOverview:
    from quantos.agents.base import AgentContext

    context = AgentContext()
    all_strategies = []
    for researcher in orch.researchers:
        genomes = researcher.generate_hypotheses(context)
        from quantos.core.enums import StrategyLifecycle
        from quantos.models.domain import StrategyGenome, StrategyState

        for g in genomes:
            all_strategies.append(
                StrategyState(genome=g, lifecycle=StrategyLifecycle.HYPOTHESIS)
            )

    options_mgr = OptionsPortfolioManager()
    from quantos.models.domain import MarketRegimeState

    allocations = options_mgr.balance_portfolio(all_strategies, MarketRegimeState())

    return PortfolioOverview(
        strategy_count=len(all_strategies),
        options_allocation=allocations,
    )
