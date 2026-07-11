"""Market and regime history persistence."""

from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from quantos.data.models import MarketState
from quantos.db.models import MarketStateRecord, RegimeHistoryRecord
from quantos.models.domain import RegimeIntelligence


class MarketRepository:
    """Persists market state snapshots and regime history."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_market_state(self, state: MarketState) -> str:
        flat = state.to_flat_dict()
        record = MarketStateRecord(
            id=str(uuid4()),
            snapshot=state.model_dump(mode="json"),
            vix=flat.get("vix"),
            spy_momentum_20d=flat.get("spy_momentum_20d"),
            yield_curve_spread=flat.get("yield_curve_spread"),
            cpi_yoy=flat.get("cpi_yoy"),
        )
        self._session.add(record)
        await self._session.commit()
        return record.id

    async def save_regime(self, intel: RegimeIntelligence, market_state_id: str | None = None) -> str:
        record = RegimeHistoryRecord(
            id=str(uuid4()),
            regime=intel.regime.value,
            confidence=intel.confidence,
            active_regimes=[r.value for r in intel.active_regimes],
            historical_analogs=intel.historical_analogs,
            recommended_strategies=intel.recommended_strategies,
            indicators=intel.indicators,
            market_state_id=market_state_id,
            narrative=intel.narrative,
        )
        self._session.add(record)
        await self._session.commit()
        return record.id

    async def list_market_states(self, limit: int = 50) -> list[MarketStateRecord]:
        result = await self._session.execute(
            select(MarketStateRecord).order_by(MarketStateRecord.created_at.desc()).limit(limit)
        )
        return list(result.scalars())

    async def list_regime_history(self, limit: int = 50) -> list[RegimeHistoryRecord]:
        result = await self._session.execute(
            select(RegimeHistoryRecord).order_by(RegimeHistoryRecord.created_at.desc()).limit(limit)
        )
        return list(result.scalars())

    async def find_analog_states(
        self,
        vix: float,
        momentum: float,
        limit: int = 10,
    ) -> list[MarketStateRecord]:
        """Find historical snapshots with similar volatility and momentum."""
        result = await self._session.execute(
            select(MarketStateRecord)
            .where(MarketStateRecord.vix.isnot(None))
            .order_by(MarketStateRecord.created_at.desc())
            .limit(200)
        )
        records = list(result.scalars())
        scored = []
        for r in records:
            if r.vix is None or r.spy_momentum_20d is None:
                continue
            dist = abs(r.vix - vix) + abs(r.spy_momentum_20d - momentum) * 100
            scored.append((dist, r))
        scored.sort(key=lambda x: x[0])
        return [r for _, r in scored[:limit]]
