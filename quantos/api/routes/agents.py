"""Agent orchestration API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from quantos.agents.orchestrator import CycleResult, Orchestrator
from quantos.api.state import get_orchestrator
from quantos.data.aggregator import DataAggregator
from quantos.intelligence.regime_engine import RegimeEngine
from quantos.system.activity import get_activity_bus
from quantos.system.agents_registry import build_agent_cards

router = APIRouter()


class CycleRequest(BaseModel):
    market_data: dict[str, Any] = Field(default_factory=dict)


class CycleResponse(BaseModel):
    cycle_id: str
    regime: str | None = None
    risk_verdict: str | None = None
    allocations: dict[str, float] = Field(default_factory=dict)
    events_count: int = 0
    duration_seconds: float | None = None


@router.post("/cycle", response_model=CycleResponse)
async def run_cycle(
    request: CycleRequest,
    orch: Orchestrator = Depends(get_orchestrator),
) -> CycleResponse:
    """Execute one full QuantOS research → allocate → execute → learn cycle."""
    bus = get_activity_bus()
    await bus.publish("Agent cycle started", type="agent", source="orchestrator")

    result: CycleResult = await orch.run_cycle(market_data=request.market_data)

    duration = None
    if result.completed_at:
        duration = (result.completed_at - result.started_at).total_seconds()

    await bus.publish(
        f"Cycle {result.cycle_id} complete — {len(result.events)} events",
        type="success",
        source="orchestrator",
        why=f"Regime: {result.regime_state.regime.value if result.regime_state else 'unknown'}",
    )

    return CycleResponse(
        cycle_id=result.cycle_id,
        regime=result.regime_state.regime.value if result.regime_state else None,
        risk_verdict=result.risk_assessment.verdict.value if result.risk_assessment else None,
        allocations=result.allocations,
        events_count=len(result.events),
        duration_seconds=duration,
    )


@router.get("/status")
async def agent_status(orch: Orchestrator = Depends(get_orchestrator)) -> dict:
    regime = None
    try:
        state = DataAggregator().get_market_state()
        regime = RegimeEngine().analyze(state).regime.value
    except Exception:
        pass

    cards = build_agent_cards(
        kill_switch=orch.risk_governor.kill_switch_active,
        execution_mode=orch.execution._broker_mode,
        regime=regime,
    )

    return {
        "agents": cards,
        "kill_switch": orch.risk_governor.kill_switch_active,
        "execution_mode": orch.execution._broker_mode,
        "regime": regime,
    }
