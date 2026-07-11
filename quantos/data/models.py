"""Unified market data models."""

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from quantos.core.enums import MarketRegime


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EquitySnapshot(BaseModel):
    symbol: str
    price: float = 0.0
    change_1d: float = 0.0
    change_20d: float = 0.0
    volume: float = 0.0
    volume_ratio: float = 1.0  # vs 20d average
    realized_vol_20d: float = 0.0
    trend_50d: float = 0.0  # % above/below 50d MA
    trend_200d: float = 0.0


class OptionsSnapshot(BaseModel):
    vix: float = 0.0
    vix_3m: float | None = None
    iv_term_structure: float | None = None  # VIX / VIX3M - 1
    put_call_ratio: float = 1.0
    skew_proxy: float = 0.0  # VIX - realized vol spread


class MacroSnapshot(BaseModel):
    fed_funds_rate: float | None = None
    yield_10y: float | None = None
    yield_2y: float | None = None
    yield_curve_spread: float | None = None  # 10y - 2y
    cpi_yoy: float | None = None
    unemployment: float | None = None
    dollar_index: float | None = None


class RatesSnapshot(BaseModel):
    fed_funds_rate: float | None = None
    yield_10y: float | None = None
    yield_2y: float | None = None
    yield_curve_spread: float | None = None


class VolatilitySnapshot(BaseModel):
    vix: float = 0.0
    realized_vol_20d: float = 0.0
    iv_term_structure: float | None = None
    put_call_ratio: float = 1.0
    skew_proxy: float = 0.0
    regime: str = "normal"  # low | normal | elevated | crisis


class InflationSnapshot(BaseModel):
    cpi_yoy: float | None = None
    unemployment: float | None = None
    regime: str = "stable"  # disinflation | stable | elevated


class LiquiditySnapshot(BaseModel):
    dollar_index: float | None = None
    volume_ratio_spy: float = 1.0
    breadth_positive: float = 0.5
    regime: str = "normal"  # tight | normal | abundant


class SentimentSnapshot(BaseModel):
    news_sentiment: float = 0.0  # -1 to 1
    fear_greed_proxy: float = 0.5  # 0 to 1
    earnings_surprise_tone: float = 0.0
    sources: list[str] = Field(default_factory=list)


class RegimeSnapshot(BaseModel):
    primary: MarketRegime = MarketRegime.UNKNOWN
    confidence: float = 0.0
    active_regimes: list[MarketRegime] = Field(default_factory=list)


class MarketState(BaseModel):
    """Complete market snapshot for agent consumption."""

    equities: dict[str, EquitySnapshot] = Field(default_factory=dict)
    volatility: VolatilitySnapshot = Field(default_factory=VolatilitySnapshot)
    rates: RatesSnapshot = Field(default_factory=RatesSnapshot)
    inflation: InflationSnapshot = Field(default_factory=InflationSnapshot)
    liquidity: LiquiditySnapshot = Field(default_factory=LiquiditySnapshot)
    sentiment: SentimentSnapshot = Field(default_factory=SentimentSnapshot)
    regime: RegimeSnapshot = Field(default_factory=RegimeSnapshot)

    # Legacy nested snapshots (backward compatible)
    options: OptionsSnapshot = Field(default_factory=OptionsSnapshot)
    macro: MacroSnapshot = Field(default_factory=MacroSnapshot)
    breadth: dict[str, float] = Field(default_factory=dict)
    correlations: dict[str, float] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=_utcnow)

    def to_flat_dict(self) -> dict[str, Any]:
        """Flatten for backward-compatible market_data dict."""
        spy = self.equities.get("SPY")
        return {
            "vix": self.volatility.vix or self.options.vix,
            "spy_momentum_20d": spy.change_20d if spy else 0.0,
            "spy_price": spy.price if spy else 0.0,
            "spy_vol_20d": spy.realized_vol_20d if spy else 0.0,
            "put_call_ratio": self.volatility.put_call_ratio or self.options.put_call_ratio,
            "credit_spread": -(self.rates.yield_curve_spread or self.macro.yield_curve_spread or 0),
            "yield_curve_spread": self.rates.yield_curve_spread or self.macro.yield_curve_spread or 0.0,
            "yield_10y": self.rates.yield_10y or self.macro.yield_10y or 0.0,
            "cpi_yoy": self.inflation.cpi_yoy or self.macro.cpi_yoy,
            "unemployment": self.inflation.unemployment or self.macro.unemployment,
            "fed_funds_rate": self.rates.fed_funds_rate or self.macro.fed_funds_rate,
            "fear_greed": self.sentiment.fear_greed_proxy,
            "liquidity_regime": self.liquidity.regime,
            "volatility_regime": self.volatility.regime,
            "regime": self.regime.primary.value,
            "breadth": self.breadth,
        }

