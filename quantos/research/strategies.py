"""Strategy signal generators — maps genomes to executable backtests."""

import numpy as np
import pandas as pd

from quantos.core.enums import BacktestTemplate
from quantos.models.domain import StrategyGenome


def generate_signals(
    prices: pd.DataFrame, genome: StrategyGenome
) -> tuple[pd.Series, pd.Series, str]:
    """
    Generate entry/exit signals for a strategy genome.
    Returns (entries, exits, primary_symbol).
    """
    template = genome.backtest_template
    params = genome.parameters
    primary = genome.symbols[0] if genome.symbols else prices.columns[0]

    generators = {
        BacktestTemplate.MA_TREND: _ma_trend,
        BacktestTemplate.DUAL_MOMENTUM: _dual_momentum,
        BacktestTemplate.DONCHIAN_BREAKOUT: _donchian_breakout,
        BacktestTemplate.RSI_MEAN_REVERSION: _rsi_mean_reversion,
        BacktestTemplate.VOL_REGIME_FADE: _vol_regime_fade,
        BacktestTemplate.PAIRS_SPREAD: _pairs_spread,
    }

    if template not in generators:
        raise ValueError(f"Strategy '{genome.name}' is not backtestable with equity data")

    return generators[template](prices, params, primary)


def _ma_trend(
    prices: pd.DataFrame, params: dict, primary: str
) -> tuple[pd.Series, pd.Series, str]:
    """200-day (configurable) moving average trend following."""
    symbol = primary if primary in prices.columns else prices.columns[0]
    close = prices[symbol]
    window = int(params.get("ma_window", 200))
    ma = close.rolling(window).mean()

    entries = (close > ma) & (close.shift(1) <= ma.shift(1))
    exits = (close < ma) & (close.shift(1) >= ma.shift(1))
    return entries.fillna(False), exits.fillna(False), symbol


def _dual_momentum(
    prices: pd.DataFrame, params: dict, primary: str
) -> tuple[pd.Series, pd.Series, str]:
    """Dual momentum: hold best asset with positive 12-1 month momentum."""
    lookback = int(params.get("lookback_months", 12)) * 21
    skip = int(params.get("skip_months", 1)) * 21

    momentum = prices.pct_change(lookback).shift(skip)
    max_momentum = momentum.max(axis=1)
    positive = max_momentum > 0

    entries = positive & ~positive.shift(1).fillna(False).astype(bool)
    exits = (~positive.astype(bool)) & positive.shift(1).fillna(False).astype(bool)

    # Use primary symbol exposure proxy for metrics
    symbol = primary if primary in prices.columns else prices.columns[0]
    return entries.fillna(False), exits.fillna(False), symbol


def _donchian_breakout(
    prices: pd.DataFrame, params: dict, primary: str
) -> tuple[pd.Series, pd.Series, str]:
    symbol = primary if primary in prices.columns else prices.columns[0]
    close = prices[symbol]
    channel = int(params.get("channel_days", 20))
    upper = close.rolling(channel).max()

    entries = close >= upper.shift(1)
    exits = close < close.rolling(channel).mean()
    return entries.fillna(False), exits.fillna(False), symbol


def _rsi_mean_reversion(
    prices: pd.DataFrame, params: dict, primary: str
) -> tuple[pd.Series, pd.Series, str]:
    symbol = primary if primary in prices.columns else prices.columns[0]
    close = prices[symbol]
    period = int(params.get("rsi_period", 14))
    oversold = float(params.get("oversold_threshold", 30))
    hold_days = int(params.get("holding_days", 5))

    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    entries = rsi < oversold
    # Time-based exit after holding period
    exits = entries.shift(hold_days).fillna(False)
    return entries.fillna(False), exits.fillna(False), symbol


def _vol_regime_fade(
    prices: pd.DataFrame, params: dict, primary: str
) -> tuple[pd.Series, pd.Series, str]:
    """Fade extreme realized volatility spikes (VIX proxy)."""
    symbol = primary if primary in prices.columns else prices.columns[0]
    close = prices[symbol]
    window = int(params.get("vol_window", 20))
    z_entry = float(params.get("z_entry", 2.0))
    hold_days = int(params.get("max_holding_days", 10))

    returns = close.pct_change()
    realized_vol = returns.rolling(window).std() * np.sqrt(252)
    z = (realized_vol - realized_vol.rolling(252).mean()) / realized_vol.rolling(252).std()

    entries = z > z_entry  # vol spike → buy (fade)
    exits = entries.shift(hold_days).fillna(False) | (z < float(params.get("z_exit", 0.5)))
    return entries.fillna(False), exits.fillna(False), symbol


def _pairs_spread(
    prices: pd.DataFrame, params: dict, primary: str
) -> tuple[pd.Series, pd.Series, str]:
    """Simplified pairs trade on first two symbols."""
    if len(prices.columns) < 2:
        symbol = prices.columns[0]
        return pd.Series(False, index=prices.index), pd.Series(False, index=prices.index), symbol

    a, b = prices.columns[0], prices.columns[1]
    spread = prices[a] / prices[b]
    z = (spread - spread.rolling(60).mean()) / spread.rolling(60).std()
    entry_z = float(params.get("entry_z", 2.0))

    entries = z < -entry_z
    exits = z.abs() < float(params.get("exit_z", 0.5))
    return entries.fillna(False), exits.fillna(False), a
