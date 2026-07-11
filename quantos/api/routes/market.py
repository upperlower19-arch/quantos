"""Market data and regime intelligence API."""

from fastapi import APIRouter, Depends

from quantos.data.aggregator import DataAggregator
from quantos.intelligence.regime_engine import RegimeEngine

router = APIRouter()


@router.get("/state")
async def get_market_state() -> dict:
    """Fetch complete live market state."""
    aggregator = DataAggregator()
    state = aggregator.get_market_state()
    return {
        "equities": {k: v.model_dump() for k, v in state.equities.items()},
        "options": state.options.model_dump(),
        "macro": state.macro.model_dump(),
        "sentiment": state.sentiment.model_dump(),
        "breadth": state.breadth,
        "correlations": state.correlations,
        "updated_at": state.updated_at.isoformat(),
    }


@router.get("/regime")
async def get_regime_intelligence() -> dict:
    """Fetch regime classification with historical analogs and strategy recommendations."""
    aggregator = DataAggregator()
    state = aggregator.get_market_state()
    engine = RegimeEngine()
    intel = engine.analyze(state)

    return {
        "regime": intel.regime.value,
        "confidence": intel.confidence,
        "active_regimes": [r.value for r in intel.active_regimes],
        "narrative": intel.narrative,
        "historical_analogs": intel.historical_analogs,
        "recommended_strategies": intel.recommended_strategies,
        "strategies_to_avoid": intel.strategies_to_avoid,
        "market_summary": intel.market_state_summary,
        "indicators": intel.indicators,
    }


@router.get("/equities/{symbol}")
async def get_equity_snapshot(symbol: str) -> dict:
    """Fetch single equity snapshot."""
    from quantos.data.market_provider import MarketProvider

    provider = MarketProvider()
    snap = provider.get_equity_snapshots([symbol.upper()])
    if symbol.upper() not in snap:
        return {"error": f"No data for {symbol}"}
    return snap[symbol.upper()].model_dump()
