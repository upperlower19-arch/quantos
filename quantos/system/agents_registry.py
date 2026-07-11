"""Agent roster — personality, roles, and live status for the UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentProfile:
    id: str
    name: str
    role: str
    personality: str
    avatar_emoji: str
    department: str


AGENT_PROFILES: list[AgentProfile] = [
    AgentProfile(
        id="market_intelligence",
        name="Atlas",
        role="Chief Market Scientist",
        personality="Calm, observant. Speaks in regime narratives and historical analogs.",
        avatar_emoji="🌐",
        department="Market Intelligence",
    ),
    AgentProfile(
        id="research_scientist",
        name="Nova",
        role="Autonomous Discovery",
        personality="Curious and rigorous. Generates hypotheses from live market context.",
        avatar_emoji="🔬",
        department="Research Lab",
    ),
    AgentProfile(
        id="momentum",
        name="Kai",
        role="Momentum Researcher",
        personality="Trend-focused. Hunts persistent cross-sectional strength.",
        avatar_emoji="📈",
        department="Research Lab",
    ),
    AgentProfile(
        id="mean_reversion",
        name="Sage",
        role="Mean Reversion Researcher",
        personality="Patient contrarian. Waits for statistical extremes.",
        avatar_emoji="↩️",
        department="Research Lab",
    ),
    AgentProfile(
        id="options",
        name="Vega",
        role="Options Researcher",
        personality="Volatility specialist. Thinks in Greeks and tail scenarios.",
        avatar_emoji="🎯",
        department="Options Lab",
    ),
    AgentProfile(
        id="volatility",
        name="Storm",
        role="Volatility Researcher",
        personality="Regime-aware. Fades vol spikes when evidence supports it.",
        avatar_emoji="⚡",
        department="Research Lab",
    ),
    AgentProfile(
        id="event",
        name="Echo",
        role="Event Researcher",
        personality="Macro-attentive. Links catalysts to asymmetric payoffs.",
        avatar_emoji="📡",
        department="Research Lab",
    ),
    AgentProfile(
        id="cro",
        name="Helix",
        role="Chief Research Officer",
        personality="Synthesizes research output into an institutional agenda.",
        avatar_emoji="🧬",
        department="Research Lab",
    ),
    AgentProfile(
        id="cio",
        name="Apex",
        role="Chief Investment Officer",
        personality="Decisive allocator. Balances edge, regime, and capacity.",
        avatar_emoji="💎",
        department="Portfolio",
    ),
    AgentProfile(
        id="risk_governor",
        name="Sentinel",
        role="Risk Governor",
        personality="Survival-first authority. Can halt everything instantly.",
        avatar_emoji="🛡️",
        department="Risk Center",
    ),
    AgentProfile(
        id="execution",
        name="Pulse",
        role="Execution Engine",
        personality="Precise and latency-aware. Reports fills and slippage.",
        avatar_emoji="⚙️",
        department="Execution",
    ),
    AgentProfile(
        id="learning",
        name="Mnemos",
        role="Learning Agent",
        personality="Institutional memory keeper. Extracts lessons from outcomes.",
        avatar_emoji="🧠",
        department="Research Memory",
    ),
]


def build_agent_cards(
    *,
    kill_switch: bool,
    execution_mode: str,
    regime: str | None = None,
    active_task: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Build live agent cards with personality and inferred progress."""
    cards: list[dict[str, Any]] = []
    task_map = active_task or {}

    for profile in AGENT_PROFILES:
        status = "active"
        progress = 100
        current_task = task_map.get(profile.id, "Standing by — awaiting cycle trigger")
        confidence = 0.85

        if profile.id == "risk_governor" and kill_switch:
            status = "alert"
            current_task = "Kill switch ACTIVE — all execution halted"
            confidence = 1.0
            progress = 100
        elif profile.id == "execution":
            if execution_mode == "disabled":
                status = "idle"
                current_task = "Execution disabled in configuration"
                progress = 0
                confidence = 1.0
            else:
                current_task = f"Broker mode: {execution_mode}"
        elif profile.id == "market_intelligence" and regime:
            current_task = f"Monitoring {regime.replace('_', ' ')} regime"
            confidence = 0.9

        cards.append(
            {
                "id": profile.id,
                "name": profile.name,
                "role": profile.role,
                "personality": profile.personality,
                "avatar": profile.avatar_emoji,
                "department": profile.department,
                "status": status,
                "progress": progress,
                "current_task": current_task,
                "confidence": confidence,
                "why": _agent_why(profile.id, kill_switch, execution_mode, regime),
            }
        )
    return cards


def _agent_why(agent_id: str, kill_switch: bool, execution_mode: str, regime: str | None) -> str:
    reasons = {
        "market_intelligence": "Continuously ingests live market data and classifies regime for all downstream agents.",
        "research_scientist": "Runs autonomous hypothesis discovery using LLM + institutional memory when configured.",
        "risk_governor": "Has veto authority over allocation and execution — survival-first design.",
        "cio": "Translates validated research into capital allocation under regime and risk constraints.",
        "execution": f"Execution mode is '{execution_mode}' — trades only proceed after risk approval.",
        "learning": "Writes lessons from experiments and trades into institutional memory for future cycles.",
    }
    if agent_id == "risk_governor" and kill_switch:
        return "Kill switch engaged — Sentinel halted execution to protect capital."
    if agent_id == "market_intelligence" and regime:
        return f"Regime classified as {regime} from live Polygon/FRED indicators."
    return reasons.get(agent_id, "Part of the QuantOS multi-agent research cycle.")
