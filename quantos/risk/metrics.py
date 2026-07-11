"""Risk metrics calculations."""

import numpy as np


def sharpe_ratio(returns: np.ndarray, risk_free_rate: float = 0.05, periods: int = 252) -> float:
    if len(returns) < 2:
        return 0.0
    excess = returns - risk_free_rate / periods
    std = np.std(excess, ddof=1)
    if std == 0:
        return 0.0
    return float(np.mean(excess) / std * np.sqrt(periods))


def sortino_ratio(returns: np.ndarray, risk_free_rate: float = 0.05, periods: int = 252) -> float:
    if len(returns) < 2:
        return 0.0
    excess = returns - risk_free_rate / periods
    downside = excess[excess < 0]
    if len(downside) == 0:
        return float("inf")
    downside_std = np.std(downside, ddof=1)
    if downside_std == 0:
        return 0.0
    return float(np.mean(excess) / downside_std * np.sqrt(periods))


def max_drawdown(equity_curve: np.ndarray) -> float:
    if len(equity_curve) < 2:
        return 0.0
    peak = np.maximum.accumulate(equity_curve)
    drawdown = (equity_curve - peak) / peak
    return float(np.min(drawdown))


def calmar_ratio(returns: np.ndarray, periods: int = 252) -> float:
    equity = np.cumprod(1 + returns)
    ann_return = (equity[-1] ** (periods / len(returns))) - 1 if len(returns) > 0 else 0
    mdd = abs(max_drawdown(equity))
    if mdd == 0:
        return 0.0
    return float(ann_return / mdd)
