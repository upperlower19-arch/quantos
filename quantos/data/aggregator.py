"""Aggregates all data providers into unified MarketState."""

import structlog

from quantos.config import Settings, get_settings
from quantos.core.enums import MarketRegime
from quantos.data.macro_provider import MacroProvider
from quantos.data.market_provider import MarketProvider
from quantos.data.models import (
    InflationSnapshot,
    LiquiditySnapshot,
    MarketState,
    RatesSnapshot,
    RegimeSnapshot,
    VolatilitySnapshot,
)
from quantos.data.options_provider import OptionsProvider
from quantos.data.sentiment_provider import SentimentProvider

logger = structlog.get_logger()


class DataAggregator:
    """Production research substrate — unified market data for all agents."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self.market = MarketProvider(self._settings)
        self.options = OptionsProvider()
        self.macro = MacroProvider()
        self.sentiment = SentimentProvider()

    def get_market_state(self, symbols: list[str] | None = None) -> MarketState:
        logger.info("fetching_market_state")
        equities = self.market.get_equity_snapshots(symbols)
        breadth = self.market.compute_breadth(equities)

        spy = equities.get("SPY")
        realized_vol = spy.realized_vol_20d if spy else 0.0

        options = self.options.get_snapshot(spy_realized_vol=realized_vol)
        macro = self.macro.get_snapshot()
        rates = self.macro.get_rates()
        sentiment = self.sentiment.get_snapshot(
            vix=options.vix,
            breadth_positive=breadth.get("pct_positive_20d", 0.5),
        )

        volatility = VolatilitySnapshot(
            vix=options.vix,
            realized_vol_20d=realized_vol,
            iv_term_structure=options.iv_term_structure,
            put_call_ratio=options.put_call_ratio,
            skew_proxy=options.skew_proxy,
            regime=self._vol_regime(options.vix),
        )

        inflation = InflationSnapshot(
            cpi_yoy=macro.cpi_yoy,
            unemployment=macro.unemployment,
            regime=self._inflation_regime(macro.cpi_yoy),
        )

        liquidity = LiquiditySnapshot(
            dollar_index=macro.dollar_index,
            volume_ratio_spy=spy.volume_ratio if spy else 1.0,
            breadth_positive=breadth.get("pct_positive_20d", 0.5),
            regime=self._liquidity_regime(breadth, macro.yield_curve_spread),
        )

        correlations = self._compute_correlations(equities)
        regime = self._quick_regime(volatility, equities, breadth, rates)

        return MarketState(
            equities=equities,
            volatility=volatility,
            rates=rates,
            inflation=inflation,
            liquidity=liquidity,
            sentiment=sentiment,
            regime=regime,
            options=options,
            macro=macro,
            breadth=breadth,
            correlations=correlations,
        )

    def _vol_regime(self, vix: float) -> str:
        if vix >= 30:
            return "crisis"
        if vix >= 22:
            return "elevated"
        if vix <= 14:
            return "low"
        return "normal"

    def _inflation_regime(self, cpi: float | None) -> str:
        if cpi is None:
            return "stable"
        if cpi >= 4.0:
            return "elevated"
        if cpi <= 2.0:
            return "disinflation"
        return "stable"

    def _liquidity_regime(self, breadth: dict, yield_spread: float | None) -> str:
        positive = breadth.get("pct_positive_20d", 0.5)
        if yield_spread is not None and yield_spread < 0 and positive < 0.4:
            return "tight"
        if positive > 0.7:
            return "abundant"
        return "normal"

    def _quick_regime(
        self,
        vol: VolatilitySnapshot,
        equities: dict,
        breadth: dict,
        rates: RatesSnapshot,
    ) -> RegimeSnapshot:
        spy = equities.get("SPY")
        momentum = spy.change_20d if spy else 0.0
        active: list[MarketRegime] = []

        if momentum > 0.03 and breadth.get("pct_above_200d_ma", 0.5) > 0.6:
            active.append(MarketRegime.BULL_MARKET)
        elif momentum < -0.05:
            active.append(MarketRegime.BEAR_MARKET)
        if vol.vix > 25:
            active.append(MarketRegime.HIGH_VOLATILITY)
        elif vol.vix < 15:
            active.append(MarketRegime.LOW_VOLATILITY)
        if rates.yield_curve_spread is not None and rates.yield_curve_spread < 0:
            active.append(MarketRegime.RISK_OFF)
        elif momentum > 0 and vol.vix < 20:
            active.append(MarketRegime.RISK_ON)

        if not active:
            active.append(MarketRegime.UNKNOWN)

        return RegimeSnapshot(
            primary=active[0],
            confidence=min(0.9, 0.4 + len(active) * 0.12),
            active_regimes=active,
        )

    def _compute_correlations(self, equities: dict) -> dict[str, float]:
        spy = equities.get("SPY")
        qqq = equities.get("QQQ")
        if not spy or not qqq:
            return {}
        same_direction = (spy.change_20d > 0) == (qqq.change_20d > 0)
        return {
            "spy_qqq_momentum_agreement": 1.0 if same_direction else -1.0,
            "spy_qqq_vol_ratio": round(
                qqq.realized_vol_20d / spy.realized_vol_20d, 2
            ) if spy.realized_vol_20d > 0 else 1.0,
        }
