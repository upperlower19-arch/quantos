"""Backtesting engine — evidence-backed strategy research."""

from __future__ import annotations

import numpy as np
import pandas as pd
import structlog

from quantos.config import Settings, get_settings
from quantos.core.enums import BacktestTemplate
from quantos.models.domain import BacktestResult, PerformanceMetrics, StrategyGenome
from quantos.research.data import MarketDataProvider
from quantos.research.strategies import generate_signals
from quantos.risk.metrics import calmar_ratio, max_drawdown, sharpe_ratio, sortino_ratio

logger = structlog.get_logger()


class BacktestEngine:
    """
    Research laboratory: runs strategy genomes against historical data
    and produces evidence-backed performance metrics.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._data = MarketDataProvider(self._settings)

    def run(
        self,
        genome: StrategyGenome,
        in_sample: bool = True,
        start: str | None = None,
        end: str | None = None,
    ) -> BacktestResult:
        if genome.backtest_template == BacktestTemplate.NOT_BACKTESTABLE:
            return BacktestResult(
                strategy_id=genome.id,
                template=genome.backtest_template,
                symbols=genome.symbols,
                passed_gates=False,
                failure_analysis="Strategy requires options/event data not yet available",
                report=f"'{genome.name}' cannot be backtested with equity data alone.",
            )

        start = start or self._settings.backtest_start_date
        end = end or self._settings.backtest_end_date
        prices = self._data.get_prices(genome.symbols, start, end)

        if in_sample:
            split_idx = int(len(prices) * self._settings.oos_split)
            prices = prices.iloc[:split_idx]
            period_label = "in-sample"
        else:
            split_idx = int(len(prices) * self._settings.oos_split)
            prices = prices.iloc[split_idx:]
            period_label = "out-of-sample"

        entries, exits, symbol = generate_signals(prices, genome)
        returns, metrics, trades = self._simulate_portfolio(prices[symbol], entries, exits)
        regime = self._analyze_regimes(prices[symbol], returns)
        failure = self._analyze_failure(regime, metrics)

        report = self._build_report(genome, metrics, regime, failure, period_label, start, end)

        return BacktestResult(
            strategy_id=genome.id,
            template=genome.backtest_template,
            symbols=genome.symbols,
            start_date=self._format_date(prices.index[0]) if len(prices) else start,
            end_date=self._format_date(prices.index[-1]) if len(prices) else end,
            in_sample=in_sample,
            metrics=metrics,
            regime_analysis=regime,
            failure_analysis=failure,
            equity_curve_sample=self._sample_equity_curve(returns),
            passed_gates=self._check_gates(metrics),
            report=report,
        )

    def run_walk_forward(self, genome: StrategyGenome, windows: int = 4) -> float:
        """Return fraction of walk-forward windows that pass Sharpe gate."""
        prices = self._data.get_prices(genome.symbols)
        window_size = len(prices) // (windows + 1)
        passes = 0

        for i in range(windows):
            segment = prices.iloc[i * window_size : (i + 2) * window_size]
            if len(segment) < 60:
                continue
            try:
                entries, exits, symbol = generate_signals(segment, genome)
                returns, metrics, _ = self._simulate_portfolio(segment[symbol], entries, exits)
                if metrics.sharpe_ratio and metrics.sharpe_ratio >= 0.5:
                    passes += 1
            except Exception:
                logger.warning("walk_forward_window_failed", window=i)

        return passes / windows if windows > 0 else 0.0

    def run_monte_carlo(self, genome: StrategyGenome, iterations: int = 200) -> float:
        """Return survival rate: fraction of bootstrapped paths with acceptable drawdown."""
        prices = self._data.get_prices(genome.symbols)
        entries, exits, symbol = generate_signals(prices, genome)
        returns, _, _ = self._simulate_portfolio(prices[symbol], entries, exits)
        daily = returns.dropna().values

        if len(daily) < 30:
            return 0.0

        survived = 0
        for _ in range(iterations):
            sample = np.random.choice(daily, size=len(daily), replace=True)
            equity = np.cumprod(1 + sample)
            if abs(max_drawdown(equity)) < 0.30:
                survived += 1

        return survived / iterations

    def _simulate_portfolio(
        self,
        close: pd.Series,
        entries: pd.Series,
        exits: pd.Series,
    ) -> tuple[pd.Series, PerformanceMetrics, int]:
        position = pd.Series(0.0, index=close.index)
        in_trade = False

        for i in range(len(close)):
            if entries.iloc[i] and not in_trade:
                in_trade = True
            elif exits.iloc[i] and in_trade:
                in_trade = False
            position.iloc[i] = 1.0 if in_trade else 0.0

        asset_returns = close.pct_change().fillna(0)
        strategy_returns = position.shift(1).fillna(0) * asset_returns

        # Count trades
        trades = int((entries.astype(int).diff() == 1).sum())

        # Turnover: position changes per year
        turnover = float(position.diff().abs().sum() / max(len(position) / 252, 1))

        metrics = self._compute_metrics(strategy_returns, turnover, trades)
        return strategy_returns, metrics, trades

    def _compute_metrics(
        self, returns: pd.Series, turnover: float, trades: int
    ) -> PerformanceMetrics:
        daily = returns.dropna().values
        if len(daily) < 2:
            return PerformanceMetrics()

        equity = np.cumprod(1 + daily)
        years = len(daily) / 252
        total_return = float(equity[-1] - 1)
        ann_return = float((equity[-1] ** (1 / years)) - 1) if years > 0 else 0.0
        vol = float(np.std(daily, ddof=1) * np.sqrt(252))
        mdd = float(max_drawdown(equity))
        sharpe = float(sharpe_ratio(daily))
        sortino = float(sortino_ratio(daily))
        calmar = float(calmar_ratio(daily))

        wins = daily[daily > 0]
        losses = daily[daily < 0]
        win_rate = float(len(wins) / len(daily[daily != 0])) if len(daily[daily != 0]) > 0 else 0
        profit_factor = (
            float(wins.sum() / abs(losses.sum())) if len(losses) > 0 and losses.sum() != 0 else None
        )
        tail = float(np.percentile(daily, 5))

        return PerformanceMetrics(
            sharpe_ratio=round(sharpe, 3),
            sortino_ratio=round(sortino, 3),
            max_drawdown=round(mdd, 4),
            total_return=round(total_return, 4),
            annualized_return=round(ann_return, 4),
            volatility=round(vol, 4),
            win_rate=round(win_rate, 3),
            profit_factor=round(profit_factor, 3) if profit_factor else None,
            calmar_ratio=round(calmar, 3),
            turnover=round(turnover, 3),
            avg_exposure=round(float((returns != 0).mean()), 3),
            tail_risk_95=round(tail, 5),
            total_trades=trades,
        )

    def _analyze_regimes(self, close: pd.Series, returns: pd.Series) -> dict:
        """Analyze performance across bull/bear/high-vol regimes."""
        asset_ret = close.pct_change().fillna(0)
        rolling_vol = asset_ret.rolling(20).std() * np.sqrt(252)
        vol_median = rolling_vol.median()

        regimes = {
            "bull": asset_ret.rolling(60).mean() > 0,
            "bear": asset_ret.rolling(60).mean() <= 0,
            "high_vol": rolling_vol > vol_median,
            "low_vol": rolling_vol <= vol_median,
        }

        analysis = {}
        for name, mask in regimes.items():
            masked = returns[mask.reindex(returns.index, fill_value=False)]
            if len(masked.dropna()) > 10:
                analysis[name] = {
                    "sharpe": round(float(sharpe_ratio(masked.dropna().values)), 3),
                    "avg_return": round(float(masked.mean() * 252), 4),
                    "days": int(len(masked.dropna())),
                }
        return analysis

    def _analyze_failure(self, regime: dict, metrics: PerformanceMetrics) -> str:
        parts = []
        if metrics.sharpe_ratio is not None and metrics.sharpe_ratio < 0.5:
            parts.append(f"Low Sharpe ({metrics.sharpe_ratio:.2f})")

        bear = regime.get("bear", {})
        bull = regime.get("bull", {})
        if bear.get("sharpe", 0) < 0 and bull.get("sharpe", 0) > 0:
            parts.append("Underperforms in bear markets — may need regime filter")
        if bear.get("sharpe", 0) < -0.5:
            parts.append(f"Bear market Sharpe: {bear['sharpe']:.2f}")

        high_vol = regime.get("high_vol", {})
        if high_vol.get("sharpe", 0) < 0:
            parts.append("Fails during high volatility regimes")

        return "; ".join(parts) if parts else "No critical failure patterns detected"

    def _check_gates(self, metrics: PerformanceMetrics) -> bool:
        return (
            metrics.sharpe_ratio is not None
            and metrics.sharpe_ratio >= self._settings.min_sharpe_ratio
            and metrics.max_drawdown is not None
            and abs(metrics.max_drawdown) < 0.30
        )

    def _build_report(
        self,
        genome: StrategyGenome,
        metrics: PerformanceMetrics,
        regime: dict,
        failure: str,
        period: str,
        start: str,
        end: str,
    ) -> str:
        lines = [
            f"Strategy: {genome.name}",
            f"Template: {genome.backtest_template.value}",
            f"Hypothesis: {genome.hypothesis}",
            f"Period ({period}): {start} to {end}",
            "",
            "Results:",
            f"  CAGR: {metrics.annualized_return:.1%}" if metrics.annualized_return else "  CAGR: N/A",
            f"  Sharpe: {metrics.sharpe_ratio:.2f}" if metrics.sharpe_ratio else "  Sharpe: N/A",
            f"  Sortino: {metrics.sortino_ratio:.2f}" if metrics.sortino_ratio else "  Sortino: N/A",
            f"  Max DD: {metrics.max_drawdown:.1%}" if metrics.max_drawdown else "  Max DD: N/A",
            f"  Win Rate: {metrics.win_rate:.1%}" if metrics.win_rate else "  Win Rate: N/A",
            f"  Turnover: {metrics.turnover:.1f}x/yr" if metrics.turnover else "  Turnover: N/A",
            f"  Trades: {metrics.total_trades}" if metrics.total_trades else "  Trades: N/A",
            "",
            "Regime Analysis:",
        ]
        for regime_name, stats in regime.items():
            lines.append(f"  {regime_name}: Sharpe={stats.get('sharpe', 'N/A')}, days={stats.get('days', 0)}")

        if failure:
            lines.extend(["", f"Failure Analysis: {failure}"])

        return "\n".join(lines)

    def _format_date(self, ts) -> str:
        if hasattr(ts, "date"):
            return str(ts.date())
        return str(ts)[:10]

    def _sample_equity_curve(self, returns: pd.Series, points: int = 50) -> list[float]:
        equity = (1 + returns.fillna(0)).cumprod()
        if len(equity) <= points:
            return [round(float(v), 4) for v in equity.values]
        indices = np.linspace(0, len(equity) - 1, points, dtype=int)
        return [round(float(equity.iloc[i]), 4) for i in indices]
