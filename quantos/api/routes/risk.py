"""Risk management API endpoints."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from quantos.agents.orchestrator import Orchestrator
from quantos.config import get_settings
from quantos.api.state import get_orchestrator

router = APIRouter()


class RiskLimitsResponse(BaseModel):
    max_daily_loss_pct: float
    max_weekly_loss_pct: float
    max_portfolio_drawdown_pct: float
    max_single_strategy_allocation_pct: float
    max_portfolio_leverage: float
    kill_switch_enabled: bool
    kill_switch_active: bool


@router.get("/limits", response_model=RiskLimitsResponse)
async def get_risk_limits(orch: Orchestrator = Depends(get_orchestrator)) -> RiskLimitsResponse:
    settings = get_settings()
    return RiskLimitsResponse(
        max_daily_loss_pct=settings.max_daily_loss_pct,
        max_weekly_loss_pct=settings.max_weekly_loss_pct,
        max_portfolio_drawdown_pct=settings.max_portfolio_drawdown_pct,
        max_single_strategy_allocation_pct=settings.max_single_strategy_allocation_pct,
        max_portfolio_leverage=settings.max_portfolio_leverage,
        kill_switch_enabled=settings.kill_switch_enabled,
        kill_switch_active=orch.risk_governor.kill_switch_active,
    )


@router.post("/kill-switch/activate")
async def activate_kill_switch(
    reason: str = "Manual activation",
    orch: Orchestrator = Depends(get_orchestrator),
) -> dict:
    orch.risk_governor.activate_kill_switch(reason)
    return {"status": "kill_switch_activated", "reason": reason}


@router.post("/kill-switch/deactivate")
async def deactivate_kill_switch(orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    orch.risk_governor.deactivate_kill_switch()
    return {"status": "kill_switch_deactivated"}
