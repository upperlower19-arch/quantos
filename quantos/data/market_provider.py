"""Equity market data provider — routes to Polygon, Alpaca, or yfinance."""

from pathlib import Path

import numpy as np
import pandas as pd
import structlog
import yfinance as yf

from quantos.config import Settings, get_settings
from quantos.core.exceptions import CapabilityUnavailableError
from quantos.data.models import EquitySnapshot
from quantos.data.polygon_provider import PolygonProvider

logger = structlog.get_logger()

DEFAULT_SYMBOLS = ["SPY", "QQQ", "IWM", "TLT", "GLD"]


class MarketProvider:
    """Fetches equity prices, volume, volatility, and trend indicators."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._cache_dir = Path(self._settings.data_cache_dir) / "market"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._polygon = PolygonProvider(self._settings)
        self._provider = self._settings.market_data_provider.lower()

    def get_equity_snapshots(self, symbols: list[str] | None = None) -> dict[str, EquitySnapshot]:
        symbols = symbols or DEFAULT_SYMBOLS
        snapshots: dict[str, EquitySnapshot] = {}
        errors: list[str] = []

        for symbol in symbols:
            try:
                snapshots[symbol] = self._fetch_snapshot(symbol)
            except Exception as exc:
                logger.warning("equity_fetch_failed", symbol=symbol, provider=self._provider, error=str(exc))
                errors.append(f"{symbol}: {exc}")

        if not snapshots:
            raise CapabilityUnavailableError(
                f"All equity fetches failed via {self._provider}: {'; '.join(errors)}"
            )
        return snapshots

    def _fetch_snapshot(self, symbol: str) -> EquitySnapshot:
        df = self._load_history(symbol)
        close = df["Close"]
        volume = df["Volume"]
        returns = close.pct_change()

        price = float(close.iloc[-1])
        change_1d = float(returns.iloc[-1]) if len(returns) > 1 else 0.0
        change_20d = float(close.iloc[-1] / close.iloc[-21] - 1) if len(close) > 21 else 0.0
        vol_20d = float(returns.tail(20).std() * np.sqrt(252)) if len(returns) > 20 else 0.0

        ma50 = close.rolling(50).mean().iloc[-1] if len(close) >= 50 else close.iloc[-1]
        ma200 = close.rolling(200).mean().iloc[-1] if len(close) >= 200 else close.iloc[-1]

        avg_vol = volume.tail(20).mean()
        vol_ratio = float(volume.iloc[-1] / avg_vol) if avg_vol > 0 else 1.0

        return EquitySnapshot(
            symbol=symbol,
            price=round(price, 2),
            change_1d=round(change_1d, 4),
            change_20d=round(change_20d, 4),
            volume=float(volume.iloc[-1]),
            volume_ratio=round(vol_ratio, 2),
            realized_vol_20d=round(vol_20d, 4),
            trend_50d=round(price / ma50 - 1, 4) if ma50 else 0.0,
            trend_200d=round(price / ma200 - 1, 4) if ma200 else 0.0,
        )

    def compute_breadth(self, snapshots: dict[str, EquitySnapshot]) -> dict[str, float]:
        if not snapshots:
            return {}
        above_50d = sum(1 for s in snapshots.values() if s.trend_50d > 0)
        above_200d = sum(1 for s in snapshots.values() if s.trend_200d > 0)
        positive_20d = sum(1 for s in snapshots.values() if s.change_20d > 0)
        n = len(snapshots)
        return {
            "pct_above_50d_ma": round(above_50d / n, 3),
            "pct_above_200d_ma": round(above_200d / n, 3),
            "pct_positive_20d": round(positive_20d / n, 3),
        }

    def _load_history(self, symbol: str) -> pd.DataFrame:
        if self._provider == "polygon":
            return self._polygon.get_daily_bars(symbol)

        if self._provider == "alpaca":
            raise CapabilityUnavailableError("Alpaca market data provider not yet implemented")

        if not self._settings.yfinance_enabled:
            raise CapabilityUnavailableError("yfinance disabled and no alternate provider configured")

        cache = self._cache_dir / f"{symbol}_daily.csv"
        if cache.exists():
            df = pd.read_csv(cache, index_col=0)
            df.index = pd.to_datetime(df.index, utc=True).tz_localize(None)
            if len(df) > 50:
                return df

        ticker = yf.Ticker(symbol)
        df = ticker.history(period="1y", auto_adjust=True)
        if df.empty:
            raise ValueError(f"No yfinance data for {symbol}")
        df.index = df.index.tz_localize(None) if df.index.tz else df.index
        df.to_csv(cache)
        return df
