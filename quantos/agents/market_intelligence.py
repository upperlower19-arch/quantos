"""Market Intelligence Agent — Chief Market Scientist."""

from quantos.agents.base import AgentContext, BaseAgent
from quantos.config import get_settings
from quantos.core.enums import AgentRole
from quantos.core.events import RegimeUpdateEvent
from quantos.data.aggregator import DataAggregator
from quantos.data.models import EquitySnapshot, MarketState
from quantos.intelligence.regime_engine import RegimeEngine
from quantos.models.domain import RegimeIntelligence


class MarketIntelligenceAgent(BaseAgent[RegimeIntelligence]):
    """
    Analyzes real market data across equities, options, macro, and sentiment
    to produce regime intelligence with historical analogs.
    """

    role = AgentRole.MARKET_INTELLIGENCE

    def __init__(self) -> None:
        super().__init__()
        self._settings = get_settings()
        self._data = DataAggregator()
        self._regime_engine = RegimeEngine()

    async def run(self, context: AgentContext) -> RegimeIntelligence:
        override: dict = context.get("market_data", {})

        try:
            state = self._data.get_market_state()
            if not state.equities:
                raise ValueError("No equity data fetched")
        except Exception as exc:
            if not self._settings.allow_mock_data:
                from quantos.core.exceptions import CapabilityUnavailableError

                raise CapabilityUnavailableError(
                    f"Market data fetch failed and mock data is disabled: {exc}"
                ) from exc
            self._log.warning("live_data_fetch_failed_using_synthetic_state")
            state = self._build_state_from_override(override)

        if override:
            state = self._apply_overrides(state, override)

        intelligence = self._regime_engine.analyze(state)

        # Persist market snapshot and regime history when database available
        try:
            from quantos.db.market_repository import MarketRepository
            from quantos.db.session import get_session_factory

            factory = get_session_factory()
            async with factory() as session:
                repo = MarketRepository(session)
                state_id = await repo.save_market_state(state)
                await repo.save_regime(intelligence, market_state_id=state_id)
        except Exception:
            self._log.debug("market_snapshot_persist_skipped")

        context.set("market_state", state)
        context.set("regime_intelligence", intelligence)
        context.set("regime_state", intelligence.to_regime_state())
        context.set("market_data", state.to_flat_dict())

        context.emit(
            RegimeUpdateEvent(
                source=self.role,
                regime=intelligence.regime,
                confidence=intelligence.confidence,
                indicators=intelligence.indicators,
            )
        )
        return intelligence

    def _apply_overrides(self, state: MarketState, override: dict) -> MarketState:
        if "vix" in override:
            state.options.vix = float(override["vix"])
            state.volatility.vix = float(override["vix"])
        if "spy_momentum_20d" in override:
            spy = state.equities.get("SPY") or EquitySnapshot(symbol="SPY", price=500)
            spy.change_20d = float(override["spy_momentum_20d"])
            state.equities["SPY"] = spy
            if spy.change_20d > 0.03:
                state.breadth["pct_above_200d_ma"] = 0.8
                state.breadth["pct_positive_20d"] = 0.75
        if "put_call_ratio" in override:
            state.options.put_call_ratio = float(override["put_call_ratio"])
            state.volatility.put_call_ratio = float(override["put_call_ratio"])
        return state

    def _build_state_from_override(self, override: dict) -> MarketState:
        momentum = float(override.get("spy_momentum_20d", 0.0))
        state = MarketState()
        state.options.vix = float(override.get("vix", 20.0))
        state.volatility.vix = state.options.vix
        state.options.put_call_ratio = float(override.get("put_call_ratio", 1.0))
        state.volatility.put_call_ratio = state.options.put_call_ratio
        spy = EquitySnapshot(
            symbol="SPY",
            price=float(override.get("spy_price", 500)),
            change_20d=momentum,
        )
        state.equities["SPY"] = spy
        if momentum > 0.03:
            state.breadth = {"pct_above_200d_ma": 0.8, "pct_positive_20d": 0.75}
        elif momentum < -0.05:
            state.breadth = {"pct_above_200d_ma": 0.2, "pct_positive_20d": 0.1}
        return state
