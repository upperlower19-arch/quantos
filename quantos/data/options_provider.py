"""Options and volatility data provider."""

import structlog
import yfinance as yf

from quantos.data.models import OptionsSnapshot

logger = structlog.get_logger()


class OptionsProvider:
    """Fetches VIX, term structure, and volatility surface proxies."""

    def get_snapshot(self, spy_realized_vol: float = 0.0) -> OptionsSnapshot:
        vix = self._fetch_last("^VIX")
        vix_3m = self._fetch_last("^VIX3M")

        iv_term = None
        if vix and vix_3m and vix_3m > 0:
            iv_term = round(vix / vix_3m - 1, 4)

        # Put/call ratio proxy from VIX level (real P/C requires options data feed)
        put_call = min(1.5, max(0.6, 0.8 + (vix - 20) * 0.02)) if vix else 1.0

        skew = round(vix - spy_realized_vol * 100, 2) if vix and spy_realized_vol else 0.0

        return OptionsSnapshot(
            vix=round(vix, 2) if vix else 20.0,
            vix_3m=round(vix_3m, 2) if vix_3m else None,
            iv_term_structure=iv_term,
            put_call_ratio=round(put_call, 3),
            skew_proxy=skew,
        )

    def _fetch_last(self, symbol: str) -> float | None:
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="5d")
            if hist.empty:
                return None
            return float(hist["Close"].iloc[-1])
        except Exception:
            logger.warning("options_fetch_failed", symbol=symbol)
            return None
