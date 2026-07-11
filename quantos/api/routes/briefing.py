"""Morning / evening briefing — aggregated real system state for Home."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from quantos.api.state import get_orchestrator
from quantos.data.aggregator import DataAggregator
from quantos.db.models import ExperimentRecord, RegimeHistoryRecord
from quantos.db.repository import ResearchRepository
from quantos.db.session import get_db
from quantos.intelligence.regime_engine import RegimeEngine
from quantos.system.agents_registry import build_agent_cards
from quantos.system.status import get_system_status

router = APIRouter()

LABEL_EXPLANATIONS: dict[str, str] = {
    "market_analyses": "Regime snapshots and live market intelligence runs from Polygon/FRED data.",
    "hypotheses_tested": "Completed experiments in PostgreSQL — each represents a tested hypothesis.",
    "strategies_promoted": "Experiments with accepted verdict — candidates for further validation.",
    "strategies_retired": "Rejected experiments — failures preserved in institutional memory.",
    "market_regime": "Primary regime from RegimeEngine analyzing live indicators.",
    "portfolio_risk": "Risk Governor posture — kill switch overrides all execution.",
}


class BriefingItem(BaseModel):
    label: str
    value: str | int | float
    status: str = "info"
    explanation: str = ""


class BriefingRecommendation(BaseModel):
    title: str
    rationale: str
    action: str | None = None
    why: str = ""


class AgentCard(BaseModel):
    id: str
    name: str
    role: str
    personality: str
    avatar: str
    department: str
    status: str
    progress: int
    current_task: str
    confidence: float
    why: str


class MorningBriefing(BaseModel):
    greeting: str
    briefing_type: str  # morning | afternoon | evening
    generated_at: str
    narrative: str = ""
    overnight_summary: list[BriefingItem] = Field(default_factory=list)
    recommendation: BriefingRecommendation | None = None
    regime: dict = Field(default_factory=dict)
    portfolio_health: dict = Field(default_factory=dict)
    system_status: dict = Field(default_factory=dict)
    recent_experiments: list[dict] = Field(default_factory=list)
    agents: list[AgentCard] = Field(default_factory=list)
    active_alerts: list[str] = Field(default_factory=list)


def _briefing_type(hour: int) -> tuple[str, str]:
    if hour < 12:
        return "morning", "Good morning."
    if hour < 18:
        return "afternoon", "Good afternoon."
    return "evening", "Good evening."


@router.get("", response_model=MorningBriefing)
@router.get("/", response_model=MorningBriefing, include_in_schema=False)
async def get_morning_briefing(
    db: AsyncSession = Depends(get_db),
) -> MorningBriefing:
    """Aggregate real backend state into the Home workspace briefing."""
    now = datetime.now(timezone.utc)
    btype, greeting = _briefing_type(now.hour)

    system = await get_system_status()
    orch = get_orchestrator()

    regime_data: dict = {"primary": "unknown", "confidence": 0.0, "narrative": ""}
    market_analyses = 0
    try:
        aggregator = DataAggregator()
        state = aggregator.get_market_state()
        intel = RegimeEngine().analyze(state)
        regime_data = {
            "primary": intel.regime.value,
            "confidence": intel.confidence,
            "narrative": intel.narrative,
            "recommended_strategies": intel.recommended_strategies[:5],
            "strategies_to_avoid": intel.strategies_to_avoid[:3],
            "analogs": intel.historical_analogs[:3],
            "vix": state.volatility.vix if state.volatility else None,
        }
        market_analyses = 1
    except Exception as exc:
        regime_data["error"] = str(exc)

    repo = ResearchRepository(db)
    experiments = await repo.list_experiments(limit=50)

    accepted = [e for e in experiments if e.verdict == "accepted"]
    rejected = [e for e in experiments if e.verdict == "rejected"]
    promoted = len(accepted)
    retired = len(rejected)

    regime_count_result = await db.execute(select(func.count()).select_from(RegimeHistoryRecord))
    regime_snapshots = regime_count_result.scalar() or 0

    exp_count_result = await db.execute(select(func.count()).select_from(ExperimentRecord))
    total_experiments = exp_count_result.scalar() or 0

    hypotheses_generated = len([e for e in experiments if e.status == "completed"])

    overnight = [
        BriefingItem(
            label="market_analyses",
            value=max(market_analyses, regime_snapshots),
            status="success",
            explanation=LABEL_EXPLANATIONS["market_analyses"],
        ),
        BriefingItem(
            label="hypotheses_tested",
            value=hypotheses_generated,
            status="success" if hypotheses_generated else "info",
            explanation=LABEL_EXPLANATIONS["hypotheses_tested"],
        ),
        BriefingItem(
            label="strategies_promoted",
            value=promoted,
            status="success" if promoted else "info",
            explanation=LABEL_EXPLANATIONS["strategies_promoted"],
        ),
        BriefingItem(
            label="strategies_retired",
            value=retired,
            status="warning" if retired else "info",
            explanation=LABEL_EXPLANATIONS["strategies_retired"],
        ),
        BriefingItem(
            label="market_regime",
            value=regime_data.get("primary", "unknown"),
            status="info",
            explanation=regime_data.get("narrative", LABEL_EXPLANATIONS["market_regime"])[:200],
        ),
        BriefingItem(
            label="portfolio_risk",
            value="unchanged" if not orch.risk_governor.kill_switch_active else "kill_switch_active",
            status="success" if not orch.risk_governor.kill_switch_active else "error",
            explanation=LABEL_EXPLANATIONS["portfolio_risk"],
        ),
    ]

    recommendation = None
    if accepted:
        best = max(
            accepted,
            key=lambda e: (e.in_sample_result.metrics.sharpe_ratio or 0) if e.in_sample_result else 0,
        )
        sharpe = best.in_sample_result.metrics.sharpe_ratio if best.in_sample_result else None
        recommendation = BriefingRecommendation(
            title=f"Review {best.genome_name}",
            rationale=best.hypothesis[:200] if best.hypothesis else best.lesson,
            action=f"/research",
            why=f"Highest Sharpe ({sharpe:.2f}) among accepted experiments." if sharpe is not None else "Top accepted experiment by verdict.",
        )
    elif regime_data.get("recommended_strategies"):
        rec = regime_data["recommended_strategies"][0]
        recommendation = BriefingRecommendation(
            title=f"Explore {rec} in current regime",
            rationale=regime_data.get("narrative", "Regime-aligned strategy research recommended."),
            action="/research",
            why=f"RegimeEngine recommends {rec} for {regime_data.get('primary', 'current')} conditions.",
        )

    alerts: list[str] = []
    for name, comp in system.get("components", {}).items():
        if comp.get("status") == "unavailable":
            alerts.append(f"{name}: {comp.get('message', 'unavailable')}")
    if orch.risk_governor.kill_switch_active:
        alerts.append("Kill switch is ACTIVE — execution halted")

    recent = [
        {
            "id": str(e.id),
            "genome_name": e.genome_name,
            "verdict": e.verdict,
            "status": e.status,
            "sharpe": e.in_sample_result.metrics.sharpe_ratio if e.in_sample_result else None,
            "hypothesis": e.hypothesis[:120],
            "why": e.lesson[:150] if e.lesson else f"Verdict: {e.verdict} from backtest pipeline.",
        }
        for e in experiments[:8]
    ]

    agents = build_agent_cards(
        kill_switch=orch.risk_governor.kill_switch_active,
        execution_mode=orch.execution._broker_mode,
        regime=regime_data.get("primary"),
    )

    narrative_parts = []
    if btype == "evening":
        narrative_parts.append("End-of-day summary from live QuantOS state.")
    else:
        narrative_parts.append("While you were away, QuantOS continued monitoring markets and research.")
    if regime_data.get("narrative"):
        narrative_parts.append(regime_data["narrative"])
    if total_experiments:
        narrative_parts.append(f"{total_experiments} experiments in institutional memory.")

    return MorningBriefing(
        greeting=greeting,
        briefing_type=btype,
        generated_at=now.isoformat(),
        narrative=" ".join(narrative_parts),
        overnight_summary=overnight,
        recommendation=recommendation,
        regime=regime_data,
        portfolio_health={
            "kill_switch": orch.risk_governor.kill_switch_active,
            "total_experiments": total_experiments,
        },
        system_status=system,
        recent_experiments=recent,
        agents=[AgentCard(**a) for a in agents],
        active_alerts=alerts,
    )
