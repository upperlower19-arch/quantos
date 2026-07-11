"""Pydantic domain models for QuantOS."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from quantos.core.enums import (
    AssetClass,
    BacktestTemplate,
    ConfidenceLevel,
    MarketRegime,
    MutationType,
    OptionsStrategyType,
    RiskVerdict,
    StrategyCategory,
    StrategyLifecycle,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MarketRegimeState(BaseModel):
    """Current market regime assessment from Market Intelligence Agent."""

    regime: MarketRegime = MarketRegime.UNKNOWN
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    active_regimes: list[MarketRegime] = Field(default_factory=list)
    indicators: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=_utcnow)
    narrative: str = ""


class RegimeIntelligence(BaseModel):
    """Enhanced regime assessment with historical analogs and strategy guidance."""

    regime: MarketRegime = MarketRegime.UNKNOWN
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    active_regimes: list[MarketRegime] = Field(default_factory=list)
    indicators: dict[str, Any] = Field(default_factory=dict)
    narrative: str = ""
    historical_analogs: list[str] = Field(default_factory=list)
    recommended_strategies: list[str] = Field(default_factory=list)
    strategies_to_avoid: list[str] = Field(default_factory=list)
    market_state_summary: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=_utcnow)

    def to_regime_state(self) -> MarketRegimeState:
        return MarketRegimeState(
            regime=self.regime,
            confidence=self.confidence,
            active_regimes=self.active_regimes,
            indicators=self.indicators,
            narrative=self.narrative,
            updated_at=self.updated_at,
        )


class PerformanceMetrics(BaseModel):
    """Risk-adjusted performance metrics for a strategy or portfolio."""

    sharpe_ratio: float | None = None
    sortino_ratio: float | None = None
    max_drawdown: float | None = None
    total_return: float | None = None
    annualized_return: float | None = None
    volatility: float | None = None
    win_rate: float | None = None
    profit_factor: float | None = None
    alpha: float | None = None
    beta: float | None = None
    calmar_ratio: float | None = None
    turnover: float | None = None
    avg_exposure: float | None = None
    tail_risk_95: float | None = None
    total_trades: int | None = None


class ValidationResult(BaseModel):
    """Result from a single validation stage in the research pipeline."""

    stage: str
    passed: bool
    metrics: dict[str, float] = Field(default_factory=dict)
    details: str = ""
    timestamp: datetime = Field(default_factory=_utcnow)


class StrategyGenome(BaseModel):
    """Executable strategy definition — the DNA of a quantitative experiment."""

    id: UUID = Field(default_factory=uuid4)
    name: str
    category: StrategyCategory
    hypothesis: str
    mathematical_basis: str = ""
    asset_class: AssetClass = AssetClass.ETF
    symbols: list[str] = Field(default_factory=lambda: ["SPY"])
    signals: list[str] = Field(default_factory=list)
    indicators: list[str] = Field(default_factory=list)
    holding_period: str = ""
    entry_rules: list[str] = Field(default_factory=list)
    exit_rules: list[str] = Field(default_factory=list)
    risk_model: dict[str, Any] = Field(default_factory=dict)
    backtest_template: BacktestTemplate = BacktestTemplate.NOT_BACKTESTABLE
    data_requirements: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    failure_conditions: list[str] = Field(default_factory=list)
    regime_compatibility: list[MarketRegime] = Field(default_factory=list)
    options_type: OptionsStrategyType | None = None
    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)

    def mutate(self, parameter_overrides: dict[str, Any]) -> "StrategyGenome":
        """Create a variant genome with mutated parameters."""
        new_params = {**self.parameters, **parameter_overrides}
        return self.model_copy(
            update={
                "id": uuid4(),
                "name": f"{self.name}_variant",
                "parameters": new_params,
                "updated_at": _utcnow(),
            }
        )


class StrategyState(BaseModel):
    """Runtime state of a strategy in the ecosystem."""

    genome: StrategyGenome
    lifecycle: StrategyLifecycle = StrategyLifecycle.IDEA
    performance: PerformanceMetrics = Field(default_factory=PerformanceMetrics)
    validation_results: list[ValidationResult] = Field(default_factory=list)
    capital_allocation_pct: float = Field(ge=0.0, le=1.0, default=0.0)
    risk_score: float = Field(ge=0.0, le=1.0, default=0.5)
    confidence_score: float = Field(ge=0.0, le=1.0, default=0.0)
    alpha_decay_rate: float = Field(default=0.0, description="Estimated alpha decay per month")
    correlation_to_portfolio: float | None = None
    last_signal_at: datetime | None = None
    promoted_at: datetime | None = None
    retired_at: datetime | None = None
    retirement_reason: str | None = None

    @property
    def id(self) -> UUID:
        return self.genome.id

    @property
    def is_live(self) -> bool:
        return self.lifecycle in (
            StrategyLifecycle.LIVE,
            StrategyLifecycle.SMALL_CAPITAL,
            StrategyLifecycle.PAPER_TRADING,
        )

    @property
    def is_promotable(self) -> bool:
        return self.lifecycle not in (
            StrategyLifecycle.RETIRED,
            StrategyLifecycle.REJECTED,
            StrategyLifecycle.LIVE,
        )


class AllocationScore(BaseModel):
    """Capital allocation scoring for CIO decisions."""

    strategy_id: UUID
    allocation_pct: float = Field(ge=0.0, le=1.0)
    risk_score: float = Field(ge=0.0, le=1.0)
    confidence_score: float = Field(ge=0.0, le=1.0)
    regime_fit: float = Field(ge=0.0, le=1.0, default=0.5)
    expected_return: float | None = None
    rationale: str = ""


class PortfolioState(BaseModel):
    """Current portfolio snapshot."""

    total_value: float = 0.0
    cash: float = 0.0
    invested: float = 0.0
    daily_pnl: float = 0.0
    weekly_pnl: float = 0.0
    total_pnl: float = 0.0
    current_drawdown: float = 0.0
    max_drawdown: float = 0.0
    leverage: float = 1.0
    strategy_allocations: dict[str, float] = Field(default_factory=dict)
    performance: PerformanceMetrics = Field(default_factory=PerformanceMetrics)
    updated_at: datetime = Field(default_factory=_utcnow)


class RiskLimits(BaseModel):
    """Configurable risk boundaries — survival first."""

    max_daily_loss_pct: float = 0.02
    max_weekly_loss_pct: float = 0.05
    max_portfolio_drawdown_pct: float = 0.15
    max_single_strategy_allocation_pct: float = 0.15
    max_portfolio_leverage: float = 1.0
    max_correlation_exposure: float = 0.7
    kill_switch_enabled: bool = True


class RiskAssessment(BaseModel):
    """Output from Risk Governor Agent."""

    verdict: RiskVerdict = RiskVerdict.APPROVED
    exposure_multiplier: float = Field(ge=0.0, le=1.0, default=1.0)
    reason: str = ""
    violations: list[str] = Field(default_factory=list)
    kill_switch_active: bool = False
    timestamp: datetime = Field(default_factory=_utcnow)


class TradeSignal(BaseModel):
    """Trading signal from a strategy."""

    strategy_id: UUID
    symbol: str
    side: str
    quantity: float
    confidence: float = Field(ge=0.0, le=1.0)
    expected_return: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    generated_at: datetime = Field(default_factory=_utcnow)


class ResearchMemory(BaseModel):
    """Persistent research insight from Learning Agent."""

    id: UUID = Field(default_factory=uuid4)
    strategy_id: UUID | None = None
    experiment_id: UUID | None = None
    insight_type: str
    summary: str
    hypothesis: str = ""
    outcome: str = ""
    lesson: str = ""
    evidence: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    embedding: list[float] | None = None
    created_at: datetime = Field(default_factory=_utcnow)


class BacktestResult(BaseModel):
    """Evidence-backed output from the research laboratory."""

    id: UUID = Field(default_factory=uuid4)
    strategy_id: UUID
    experiment_id: UUID = Field(default_factory=uuid4)
    template: BacktestTemplate
    symbols: list[str] = Field(default_factory=list)
    start_date: str = ""
    end_date: str = ""
    in_sample: bool = True
    metrics: PerformanceMetrics = Field(default_factory=PerformanceMetrics)
    regime_analysis: dict[str, Any] = Field(default_factory=dict)
    failure_analysis: str = ""
    equity_curve_sample: list[float] = Field(default_factory=list)
    passed_gates: bool = False
    report: str = ""
    created_at: datetime = Field(default_factory=_utcnow)


class Experiment(BaseModel):
    """A single research experiment: hypothesis → backtest → verdict."""

    id: UUID = Field(default_factory=uuid4)
    strategy_id: UUID
    genome_name: str
    hypothesis: str
    status: str = "pending"
    in_sample_result: BacktestResult | None = None
    out_of_sample_result: BacktestResult | None = None
    walk_forward_pass_rate: float | None = None
    monte_carlo_survival: float | None = None
    edge_assessment: EdgeAssessment | None = None
    rejection_reasons: list[str] = Field(default_factory=list)
    verdict: str = ""
    lesson: str = ""
    created_at: datetime = Field(default_factory=_utcnow)
    completed_at: datetime | None = None


class EdgeAssessment(BaseModel):
    """Bayesian assessment of whether a strategy has a real edge."""

    observed_sharpe: float = 0.0
    deflated_sharpe: float = 0.0
    probability_of_edge: float = Field(ge=0.0, le=1.0, default=0.0)
    overfitting_risk: float = Field(ge=0.0, le=1.0, default=0.0)
    probability_backtest_overfitting: float = Field(ge=0.0, le=1.0, default=0.0)
    confidence: ConfidenceLevel = ConfidenceLevel.LOW
    sample_years: float = 0.0
    num_trials_adjustment: float = 1.0
    sharpe_significance_threshold: float = 0.0
    rejection_reasons: list[str] = Field(default_factory=list)
    rationale: str = ""


class StrategyEmbedding(BaseModel):
    """Vector representation of a strategy for similarity search."""

    strategy_id: UUID
    genome_name: str
    embedding: list[float]
    category_vector: dict[str, float] = Field(default_factory=dict)
    hypothesis: str = ""
    outcome: str = ""
    market_conditions: dict[str, Any] = Field(default_factory=dict)


class MutationCandidate(BaseModel):
    """A mutated strategy variant for evolutionary search."""

    genome: StrategyGenome
    mutation_type: MutationType
    parent_name: str
    generation: int = 0
    description: str = ""


class ResearchReport(BaseModel):
    """Output from the Research Scientist Agent."""

    id: UUID = Field(default_factory=uuid4)
    hypothesis: str
    genome: StrategyGenome
    experiment: Experiment | None = None
    edge_assessment: EdgeAssessment | None = None
    interpretation: str = ""
    similar_past_experiments: list[str] = Field(default_factory=list)
    suggested_mutations: list[str] = Field(default_factory=list)
    agent_reasoning: str = ""
    verdict: str = ""
    created_at: datetime = Field(default_factory=_utcnow)


class CROReport(BaseModel):
    """Chief Research Officer monthly research summary."""

    period: str = ""
    hypotheses_generated: int = 0
    experiments_run: int = 0
    strategies_survived: int = 0
    strategies_rejected: int = 0
    best_discovery: str = ""
    best_sharpe: float | None = None
    research_gaps: list[str] = Field(default_factory=list)
    productive_researchers: list[str] = Field(default_factory=list)
    dead_strategies: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=_utcnow)


class EvolutionResult(BaseModel):
    """Result of an evolutionary strategy search."""

    parent_name: str
    generations: int
    candidates_tested: int
    survivors: list[StrategyGenome] = Field(default_factory=list)
    best_genome: StrategyGenome | None = None
    best_edge: EdgeAssessment | None = None
    lineage: list[dict[str, Any]] = Field(default_factory=list)
