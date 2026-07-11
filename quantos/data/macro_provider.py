"""Macro economic data provider — FRED primary, yfinance fallback."""

import structlog
import yfinance as yf

from quantos.config import Settings, get_settings
from quantos.data.fred_provider import FREDProvider
from quantos.data.models import MacroSnapshot, RatesSnapshot

logger = structlog.get_logger()


class MacroProvider:
    """Fetches rates, yield curve, inflation, and employment data."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._fred = FREDProvider(self._settings)

    def get_snapshot(self) -> MacroSnapshot:
        if self._settings.fred_enabled and not self._settings.fred_api_key:
            from quantos.core.exceptions import CapabilityUnavailableError

            raise CapabilityUnavailableError(
                "FRED enabled but FRED_API_KEY missing. "
                "Register free key at https://fred.stlouisfed.org/docs/api/api_key.html"
            )

        fred = self._fred.get_snapshot() if self._settings.fred_enabled else {}

        yield_10y = fred.get("yield_10y") or self._fetch_yield("^TNX")
        yield_2y = fred.get("yield_2y") or self._fetch_yield("^IRX")
        dollar = self._fetch_last("DX-Y.NYB")

        spread = None
        if yield_10y is not None and yield_2y is not None:
            spread = round(yield_10y - yield_2y, 3)

        return MacroSnapshot(
            fed_funds_rate=fred.get("fed_funds_rate") or yield_2y,
            yield_10y=yield_10y,
            yield_2y=yield_2y,
            yield_curve_spread=spread,
            cpi_yoy=fred.get("cpi_yoy"),
            unemployment=fred.get("unemployment"),
            dollar_index=dollar,
        )

    def get_rates(self) -> RatesSnapshot:
        macro = self.get_snapshot()
        return RatesSnapshot(
            fed_funds_rate=macro.fed_funds_rate,
            yield_10y=macro.yield_10y,
            yield_2y=macro.yield_2y,
            yield_curve_spread=macro.yield_curve_spread,
        )

    def _fetch_yield(self, symbol: str) -> float | None:
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="5d")
            if hist.empty:
                return None
            return round(float(hist["Close"].iloc[-1]), 3)
        except Exception:
            logger.warning("macro_fetch_failed", symbol=symbol)
            return None

    def _fetch_last(self, symbol: str) -> float | None:
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="5d")
            if hist.empty:
                return None
            return round(float(hist["Close"].iloc[-1]), 2)
        except Exception:
            return None
