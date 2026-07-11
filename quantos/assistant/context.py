"""Assistant context — gathers real evidence for streaming AI responses."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from quantos.api.state import get_orchestrator
from quantos.data.aggregator import DataAggregator
from quantos.db.repository import ResearchRepository
from quantos.intelligence.regime_engine import RegimeEngine
from quantos.system.status import get_system_status


async def gather_assistant_context(db: AsyncSession) -> dict[str, Any]:
    """Collect live backend evidence for assistant reasoning."""
    context: dict[str, Any] = {}
    orch = get_orchestrator()

    try:
        system = await get_system_status()
        context["system"] = {
            "status": system.get("status"),
            "components": {
                k: {"status": v.get("status"), "message": v.get("message")}
                for k, v in system.get("components", {}).items()
            },
        }
    except Exception as exc:
        context["system_error"] = str(exc)

    try:
        aggregator = DataAggregator()
        state = aggregator.get_market_state()
        intel = RegimeEngine().analyze(state)
        context["market"] = {
            "regime": intel.regime.value,
            "confidence": intel.confidence,
            "narrative": intel.narrative,
            "recommended_strategies": intel.recommended_strategies[:5],
            "strategies_to_avoid": intel.strategies_to_avoid[:5],
            "analogs": intel.historical_analogs[:3],
            "vix": state.volatility.vix if state.volatility else None,
        }
    except Exception as exc:
        context["market_error"] = str(exc)

    try:
        repo = ResearchRepository(db)
        experiments = await repo.list_experiments(limit=8)
        context["experiments"] = [
            {
                "name": e.genome_name,
                "verdict": e.verdict,
                "status": e.status,
                "sharpe": e.in_sample_result.metrics.sharpe_ratio if e.in_sample_result else None,
                "hypothesis": (e.hypothesis or "")[:150],
            }
            for e in experiments
        ]
    except Exception as exc:
        context["experiments_error"] = str(exc)

    context["risk"] = {
        "kill_switch": orch.risk_governor.kill_switch_active,
        "execution_mode": orch.execution._broker_mode,
    }

    return context


def format_context_block(context: dict[str, Any]) -> str:
    return json.dumps(context, indent=2, default=str)


def build_evidence_summary(context: dict[str, Any]) -> list[dict[str, str]]:
    """Structured evidence cards for non-LLM and post-stream display."""
    evidence: list[dict[str, str]] = []

    market = context.get("market")
    if market:
        evidence.append(
            {
                "label": "Market Regime",
                "value": f"{market.get('regime')} ({(market.get('confidence', 0) * 100):.0f}% confidence)",
                "why": market.get("narrative", "From live market data via RegimeEngine."),
            }
        )

    system = context.get("system")
    if system:
        healthy = sum(1 for c in system.get("components", {}).values() if c.get("status") == "healthy")
        total = len(system.get("components", {}))
        evidence.append(
            {
                "label": "System Health",
                "value": f"{healthy}/{total} components healthy",
                "why": "From /system/status — real infrastructure checks.",
            }
        )

    exps = context.get("experiments", [])
    if exps:
        accepted = sum(1 for e in exps if e.get("verdict") == "accepted")
        evidence.append(
            {
                "label": "Recent Research",
                "value": f"{len(exps)} experiments, {accepted} accepted",
                "why": "From PostgreSQL experiment records.",
            }
        )

    risk = context.get("risk", {})
    evidence.append(
        {
            "label": "Risk Posture",
            "value": "Kill switch ACTIVE" if risk.get("kill_switch") else "Normal",
            "why": f"Execution mode: {risk.get('execution_mode', 'unknown')}",
        }
    )

    return evidence
