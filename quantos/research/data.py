"""Market data provider with local caching."""

from pathlib import Path

import pandas as pd
import structlog
import yfinance as yf

from quantos.config import Settings, get_settings

logger = structlog.get_logger()

DEFAULT_UNIVERSE = ["SPY", "QQQ", "IWM"]


class MarketDataProvider:
    """Fetches and caches OHLCV data for research backtests."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._cache_dir = Path(self._settings.data_cache_dir)
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    def get_prices(
        self,
        symbols: list[str] | None = None,
        start: str | None = None,
        end: str | None = None,
    ) -> pd.DataFrame:
        symbols = symbols or DEFAULT_UNIVERSE
        start = start or self._settings.backtest_start_date
        end = end or self._settings.backtest_end_date

        frames: list[pd.Series] = []
        for symbol in symbols:
            series = self._load_symbol(symbol, start, end)
            if series is not None and not series.empty:
                frames.append(series.rename(symbol))

        if not frames:
            raise ValueError(f"No price data loaded for symbols: {symbols}")

        prices = pd.concat(frames, axis=1).dropna(how="all").ffill().dropna()
        return prices

"""Market data provider with local caching."""

from pathlib import Path

import pandas as pd
import structlog
import yfinance as yf

from quantos.config import Settings, get_settings

logger = structlog.get_logger()

DEFAULT_UNIVERSE = ["SPY", "QQQ", "IWM"]


class MarketDataProvider:
    """Fetches and caches OHLCV data for research backtests."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._cache_dir = Path(self._settings.data_cache_dir)
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    def get_prices(
        self,
        symbols: list[str] | None = None,
        start: str | None = None,
        end: str | None = None,
    ) -> pd.DataFrame:
        symbols = symbols or DEFAULT_UNIVERSE
        start = start or self._settings.backtest_start_date
        end = end or self._settings.backtest_end_date

        frames: list[pd.Series] = []
        for symbol in symbols:
            series = self._load_symbol(symbol, start, end)
            if series is not None and not series.empty:
                frames.append(series.rename(symbol))

        if not frames:
            raise ValueError(f"No price data loaded for symbols: {symbols}")

        prices = pd.concat(frames, axis=1).dropna(how="all").ffill().dropna()
        return prices

    def _load_symbol(self, symbol: str, start: str, end: str) -> pd.Series | None:
        cache_path = self._cache_dir / f"{symbol}_{start}_{end}.csv"

        if cache_path.exists():
            df = pd.read_csv(cache_path, index_col=0)
            df.index = pd.to_datetime(df.index, utc=True).tz_localize(None)
            col = "Close" if "Close" in df.columns else df.columns[0]
            return df[col]

        logger.info("fetching_market_data", symbol=symbol, start=start, end=end)
        ticker = yf.Ticker(symbol)
        df = ticker.history(start=start, end=end, auto_adjust=True)

        if df.empty:
            logger.warning("no_data_for_symbol", symbol=symbol)
            return None

        df.index = df.index.tz_localize(None) if df.index.tz else df.index
        df.to_csv(cache_path)
        return df["Close"]
