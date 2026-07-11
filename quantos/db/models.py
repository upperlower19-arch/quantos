"""SQLAlchemy database models for persistence."""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, Float, Index, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from quantos.config import get_settings


class Base(DeclarativeBase):
    pass


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid4())


class StrategyRecord(Base):
    __tablename__ = "strategies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    hypothesis: Mapped[str] = mapped_column(Text, nullable=False)
    lifecycle: Mapped[str] = mapped_column(String(50), default="idea")
    genome: Mapped[dict] = mapped_column(JSON, default=dict)
    performance: Mapped[dict] = mapped_column(JSON, default=dict)
    capital_allocation_pct: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class ExperimentRecord(Base):
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    strategy_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    genome_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    hypothesis: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending", index=True)
    verdict: Mapped[str] = mapped_column(String(50), default="", index=True)
    lesson: Mapped[str] = mapped_column(Text, default="")
    in_sample_result: Mapped[dict] = mapped_column(JSON, default=dict)
    out_of_sample_result: Mapped[dict] = mapped_column(JSON, default=dict)
    walk_forward_pass_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    monte_carlo_survival: Mapped[float | None] = mapped_column(Float, nullable=True)
    rejection_reasons: Mapped[list] = mapped_column(JSON, default=list)
    edge_assessment: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TradeRecord(Base):
    __tablename__ = "trades"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    strategy_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    side: Mapped[str] = mapped_column(String(10), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    fill_price: Mapped[float] = mapped_column(Float, nullable=False)
    slippage_bps: Mapped[float] = mapped_column(Float, default=0.0)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ResearchMemoryRecord(Base):
    __tablename__ = "research_memory"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    strategy_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    experiment_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    insight_type: Mapped[str] = mapped_column(String(100), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    hypothesis: Mapped[str] = mapped_column(Text, default="")
    outcome: Mapped[str] = mapped_column(String(50), default="", index=True)
    lesson: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[list] = mapped_column(JSON, default=list)
    embedding_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class CycleRecord(Base):
    __tablename__ = "agent_cycles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    cycle_id: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    regime: Mapped[str | None] = mapped_column(String(50), nullable=True)
    risk_verdict: Mapped[str | None] = mapped_column(String(50), nullable=True)
    allocations: Mapped[dict] = mapped_column(JSON, default=dict)
    events_count: Mapped[int] = mapped_column(default=0)
    kill_switch_active: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StrategyEmbeddingRecord(Base):
    __tablename__ = "strategy_embeddings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    strategy_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    genome_name: Mapped[str] = mapped_column(String(255), nullable=False)
    embedding_json: Mapped[list] = mapped_column(JSON, default=list)
    category_vector: Mapped[dict] = mapped_column(JSON, default=dict)
    hypothesis: Mapped[str] = mapped_column(Text, default="")
    outcome: Mapped[str] = mapped_column(String(50), default="", index=True)
    market_conditions: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AgentReasoningRecord(Base):
    __tablename__ = "agent_reasoning"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    agent_role: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    strategy_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    experiment_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    interpretation: Mapped[str] = mapped_column(Text, default="")
    verdict: Mapped[str] = mapped_column(String(50), default="")
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CROReportRecord(Base):
    __tablename__ = "cro_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    period: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    report: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class MarketStateRecord(Base):
    __tablename__ = "market_states"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    vix: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    spy_momentum_20d: Mapped[float | None] = mapped_column(Float, nullable=True)
    yield_curve_spread: Mapped[float | None] = mapped_column(Float, nullable=True)
    cpi_yoy: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class RegimeHistoryRecord(Base):
    __tablename__ = "regime_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    regime: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    active_regimes: Mapped[list] = mapped_column(JSON, default=list)
    historical_analogs: Mapped[list] = mapped_column(JSON, default=list)
    recommended_strategies: Mapped[list] = mapped_column(JSON, default=list)
    indicators: Mapped[dict] = mapped_column(JSON, default=dict)
    market_state_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    narrative: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)

