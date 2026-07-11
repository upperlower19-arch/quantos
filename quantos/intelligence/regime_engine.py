"""Regime Intelligence Engine — environment-aware market classification."""

from quantos.core.enums import MarketRegime, StrategyCategory
from quantos.data.models import MarketState
from quantos.models.domain import RegimeIntelligence


# Historical regime analogs for pattern matching
HISTORICAL_ANALOGS = {
    "crisis": {"years": ["2008", "2020"], "vix_min": 35, "momentum_max": -0.10},
    "inflation_bear": {"years": ["2022"], "vix_min": 20, "yield_curve_max": 0},
    "bull_expansion": {"years": ["2017", "2021"], "vix_max": 18, "momentum_min": 0.05},
    "recovery": {"years": ["2009", "2020-H2"], "vix_range": (20, 30), "momentum_min": 0.02},
}

REGIME_STRATEGY_MAP: dict[MarketRegime, list[str]] = {
    MarketRegime.BULL_MARKET: ["spy_200d_trend", "dual_momentum_12_1", "breakout_20d_high"],
    MarketRegime.BEAR_MARKET: ["pairs_cointegration", "vol_regime_switch"],
    MarketRegime.HIGH_VOLATILITY: ["vol_regime_switch", "rsi_oversold_bounce"],
    MarketRegime.LOW_VOLATILITY: ["covered_call_income", "spy_200d_trend"],
    MarketRegime.RISK_ON: ["dual_momentum_12_1", "breakout_20d_high"],
    MarketRegime.RISK_OFF: ["vol_regime_switch", "pairs_cointegration"],
}


class RegimeEngine:
    """
    Classifies market environment with historical analogs and strategy recommendations.

    Most strategies fail because the environment changed — not because they're bad.
    """

    def analyze(
        self,
        state: MarketState,
        historical_snapshots: list[dict] | None = None,
    ) -> RegimeIntelligence:
        spy = state.equities.get("SPY")
        vix = state.options.vix
        momentum_20d = spy.change_20d if spy else 0.0
        yield_spread = state.macro.yield_curve_spread
        breadth = state.breadth.get("pct_above_200d_ma", 0.5)

        active_regimes: list[MarketRegime] = []
        indicators = state.to_flat_dict()

        # Bull / Bear
        if momentum_20d > 0.03 and breadth > 0.6:
            active_regimes.append(MarketRegime.BULL_MARKET)
        elif momentum_20d < -0.05 or breadth < 0.3:
            active_regimes.append(MarketRegime.BEAR_MARKET)

        # Volatility regime
        if vix > 25:
            active_regimes.append(MarketRegime.HIGH_VOLATILITY)
        elif vix < 15:
            active_regimes.append(MarketRegime.LOW_VOLATILITY)

        # Risk on / off
        if yield_spread is not None and yield_spread < 0 and momentum_20d > 0:
            active_regimes.append(MarketRegime.RISK_OFF)  # inverted curve + stress
        elif state.sentiment.fear_greed_proxy > 0.6 and momentum_20d > 0:
            active_regimes.append(MarketRegime.RISK_ON)
        elif vix > 28 or state.options.put_call_ratio > 1.1:
            active_regimes.append(MarketRegime.RISK_OFF)

        if not active_regimes:
            active_regimes.append(MarketRegime.UNKNOWN)

        primary = self._select_primary(active_regimes)
        confidence = self._compute_confidence(active_regimes, state)
        analogs = self._find_historical_analogs(vix, momentum_20d, yield_spread)
        if historical_snapshots:
            analogs.extend(self._analogs_from_history(vix, momentum_20d, historical_snapshots))
            analogs = list(dict.fromkeys(analogs))
        recommended = self._recommend_strategies(active_regimes)
        avoid = self._strategies_to_avoid(active_regimes, state)
        narrative = self._build_narrative(primary, active_regimes, analogs, state)

        return RegimeIntelligence(
            regime=primary,
            confidence=confidence,
            active_regimes=active_regimes,
            indicators=indicators,
            narrative=narrative,
            historical_analogs=analogs,
            recommended_strategies=recommended,
            strategies_to_avoid=avoid,
            market_state_summary=self._summarize_state(state),
        )

    def _select_primary(self, regimes: list[MarketRegime]) -> MarketRegime:
        priority = [
            MarketRegime.RISK_OFF,
            MarketRegime.HIGH_VOLATILITY,
            MarketRegime.BEAR_MARKET,
            MarketRegime.BULL_MARKET,
            MarketRegime.RISK_ON,
            MarketRegime.LOW_VOLATILITY,
        ]
        for r in priority:
            if r in regimes:
                return r
        return regimes[0]

    def _compute_confidence(self, regimes: list[MarketRegime], state: MarketState) -> float:
        base = 0.4 + len(regimes) * 0.12
        if state.equities:
            base += 0.1
        if state.macro.yield_10y is not None:
            base += 0.05
        return min(0.95, base)

    def _find_historical_analogs(
        self, vix: float, momentum: float, yield_spread: float | None
    ) -> list[str]:
        analogs = []
        if vix > 35 and momentum < -0.05:
            analogs.extend(["2008 Financial Crisis", "2020 COVID Crash"])
        elif vix > 25 and momentum < 0:
            analogs.append("2022 Inflation Bear Market")
        elif vix < 16 and momentum > 0.05:
            analogs.extend(["2017 Low-Vol Bull", "2021 Recovery Rally"])
        elif vix > 20 and momentum > 0.02:
            analogs.append("2020-H2 Recovery")
        if yield_spread is not None and yield_spread < 0:
            analogs.append("Yield Curve Inversion Periods")
        return list(dict.fromkeys(analogs))  # dedupe preserving order

    def _analogs_from_history(
        self, vix: float, momentum: float, snapshots: list[dict]
    ) -> list[str]:
        """Match current conditions to stored market state snapshots."""
        matches = []
        for snap in snapshots:
            snap_vix = snap.get("vix")
            snap_mom = snap.get("spy_momentum_20d")
            if snap_vix is None or snap_mom is None:
                continue
            dist = abs(snap_vix - vix) + abs(snap_mom - momentum) * 100
            if dist < 8:
                created = snap.get("created_at", "historical")
                matches.append(f"DB analog {created} (VIX={snap_vix:.0f}, mom={snap_mom:.1%})")
        return matches[:3]

    def _recommend_strategies(self, regimes: list[MarketRegime]) -> list[str]:
        recommended: list[str] = []
        for regime in regimes:
            for s in REGIME_STRATEGY_MAP.get(regime, []):
                if s not in recommended:
                    recommended.append(s)
        return recommended[:6]

    def _strategies_to_avoid(self, regimes: list[MarketRegime], state: MarketState) -> list[str]:
        avoid = []
        if MarketRegime.HIGH_VOLATILITY in regimes:
            avoid.extend(["rsi_oversold_bounce", "breakout_20d_high"])
        if MarketRegime.BEAR_MARKET in regimes:
            avoid.extend(["spy_200d_trend", "dual_momentum_12_1"])
        if MarketRegime.RISK_OFF in regimes:
            avoid.append("breakout_20d_high")
        if state.options.iv_term_structure and state.options.iv_term_structure > 0.1:
            avoid.append("covered_call_income")  # high front-month IV
        return list(dict.fromkeys(avoid))

    def _summarize_state(self, state: MarketState) -> dict:
        spy = state.equities.get("SPY")
        return {
            "spy_price": spy.price if spy else None,
            "spy_20d_return": spy.change_20d if spy else None,
            "vix": state.options.vix,
            "yield_curve": state.macro.yield_curve_spread,
            "breadth_200d": state.breadth.get("pct_above_200d_ma"),
            "fear_greed": state.sentiment.fear_greed_proxy,
        }

    def _build_narrative(
        self,
        primary: MarketRegime,
        regimes: list[MarketRegime],
        analogs: list[str],
        state: MarketState,
    ) -> str:
        spy = state.equities.get("SPY")
        parts = [
            f"Primary regime: {primary.value}.",
            f"Active: {', '.join(r.value for r in regimes)}.",
            f"VIX={state.options.vix:.1f}",
        ]
        if spy:
            parts.append(f"SPY 20d={spy.change_20d:.1%}")
        if analogs:
            parts.append(f"Historical analogs: {', '.join(analogs[:3])}")
        return " ".join(parts)
