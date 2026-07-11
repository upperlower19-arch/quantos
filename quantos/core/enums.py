"""Core enumerations for QuantOS."""

from enum import StrEnum


class MarketRegime(StrEnum):
    BULL_MARKET = "bull_market"
    BEAR_MARKET = "bear_market"
    HIGH_VOLATILITY = "high_volatility"
    LOW_VOLATILITY = "low_volatility"
    RISK_ON = "risk_on"
    RISK_OFF = "risk_off"
    UNKNOWN = "unknown"


class StrategyCategory(StrEnum):
    MOMENTUM = "momentum"
    MEAN_REVERSION = "mean_reversion"
    OPTIONS = "options"
    VOLATILITY = "volatility"
    EVENT = "event"
    STAT_ARB = "stat_arb"
    RELATIVE_VALUE = "relative_value"


class StrategyLifecycle(StrEnum):
    IDEA = "idea"
    HYPOTHESIS = "hypothesis"
    BACKTESTING = "backtesting"
    OUT_OF_SAMPLE = "out_of_sample"
    RISK_ANALYSIS = "risk_analysis"
    PAPER_TRADING = "paper_trading"
    SMALL_CAPITAL = "small_capital"
    LIVE = "live"
    REDUCED = "reduced"
    RETIRED = "retired"
    REJECTED = "rejected"


class OptionsStrategyType(StrEnum):
    COVERED_CALL = "covered_call"
    CASH_SECURED_PUT = "cash_secured_put"
    BULL_CALL_SPREAD = "bull_call_spread"
    BEAR_PUT_SPREAD = "bear_put_spread"
    CALENDAR_SPREAD = "calendar_spread"
    VOLATILITY_STRATEGY = "volatility_strategy"
    TAIL_HEDGE = "tail_hedge"
    VERTICAL_SPREAD = "vertical_spread"


class AgentRole(StrEnum):
    MARKET_INTELLIGENCE = "market_intelligence"
    MOMENTUM_RESEARCHER = "momentum_researcher"
    MEAN_REVERSION_RESEARCHER = "mean_reversion_researcher"
    OPTIONS_RESEARCHER = "options_researcher"
    VOLATILITY_RESEARCHER = "volatility_researcher"
    EVENT_RESEARCHER = "event_researcher"
    CIO = "cio"
    CRO = "cro"
    RESEARCH_SCIENTIST = "research_scientist"
    RISK_GOVERNOR = "risk_governor"
    EXECUTION = "execution"
    LEARNING = "learning"


class RiskVerdict(StrEnum):
    APPROVED = "approved"
    REDUCED = "reduced"
    BLOCKED = "blocked"
    KILL_SWITCH = "kill_switch"


class OrderSide(StrEnum):
    BUY = "buy"
    SELL = "sell"


class OrderStatus(StrEnum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    FILLED = "filled"
    PARTIAL = "partial"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class ValidationStage(StrEnum):
    IN_SAMPLE = "in_sample"
    OUT_OF_SAMPLE = "out_of_sample"
    WALK_FORWARD = "walk_forward"
    MONTE_CARLO = "monte_carlo"
    STRESS_TEST = "stress_test"
    TRANSACTION_COST = "transaction_cost"


class AssetClass(StrEnum):
    EQUITY = "equity"
    ETF = "etf"
    OPTIONS = "options"
    MULTI_ASSET = "multi_asset"
    MACRO = "macro"


class BacktestTemplate(StrEnum):
    """Executable strategy templates mapped from genomes."""

    MA_TREND = "ma_trend"
    DUAL_MOMENTUM = "dual_momentum"
    DONCHIAN_BREAKOUT = "donchian_breakout"
    RSI_MEAN_REVERSION = "rsi_mean_reversion"
    VOL_REGIME_FADE = "vol_regime_fade"
    PAIRS_SPREAD = "pairs_spread"
    NOT_BACKTESTABLE = "not_backtestable"


class ExperimentStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class ConfidenceLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class MutationType(StrEnum):
    PARAMETER = "parameter"
    FILTER = "filter"
    SIZING = "sizing"
    ASSET = "asset"
    TEMPLATE = "template"
