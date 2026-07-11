"""Domain events for agent communication."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from quantos.core.enums import AgentRole, MarketRegime, RiskVerdict, StrategyLifecycle


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class DomainEvent:
    event_id: UUID = field(default_factory=uuid4)
    timestamp: datetime = field(default_factory=_utcnow)
    source: AgentRole | None = None


@dataclass
class RegimeUpdateEvent(DomainEvent):
    regime: MarketRegime = MarketRegime.UNKNOWN
    confidence: float = 0.0
    indicators: dict[str, float] = field(default_factory=dict)


@dataclass
class StrategyProposalEvent(DomainEvent):
    strategy_id: UUID = field(default_factory=uuid4)
    name: str = ""
    hypothesis: str = ""
    category: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass
class StrategyPromotionEvent(DomainEvent):
    strategy_id: UUID = field(default_factory=uuid4)
    from_stage: StrategyLifecycle = StrategyLifecycle.IDEA
    to_stage: StrategyLifecycle = StrategyLifecycle.HYPOTHESIS
    metrics: dict[str, float] = field(default_factory=dict)


@dataclass
class AllocationDecisionEvent(DomainEvent):
    allocations: dict[str, float] = field(default_factory=dict)
    rationale: str = ""
    regime: MarketRegime = MarketRegime.UNKNOWN


@dataclass
class RiskDecisionEvent(DomainEvent):
    verdict: RiskVerdict = RiskVerdict.APPROVED
    reason: str = ""
    exposure_multiplier: float = 1.0
    affected_strategies: list[str] = field(default_factory=list)


@dataclass
class TradeExecutedEvent(DomainEvent):
    order_id: UUID = field(default_factory=uuid4)
    strategy_id: UUID = field(default_factory=uuid4)
    symbol: str = ""
    side: str = ""
    quantity: float = 0.0
    fill_price: float = 0.0
    slippage_bps: float = 0.0


@dataclass
class LearningInsightEvent(DomainEvent):
    strategy_id: UUID = field(default_factory=uuid4)
    insight_type: str = ""
    summary: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
