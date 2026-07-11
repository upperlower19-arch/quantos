"""Momentum Research Agent."""

from quantos.agents.researchers.base_researcher import BaseResearcher
from quantos.agents.base import AgentContext
from quantos.core.enums import AgentRole, AssetClass, BacktestTemplate, MarketRegime, StrategyCategory
from quantos.models.domain import StrategyGenome


class MomentumResearcher(BaseResearcher):
    """Develops trend following, relative strength, breakout, and factor strategies."""

    role = AgentRole.MOMENTUM_RESEARCHER
    category = StrategyCategory.MOMENTUM

    def generate_hypotheses(self, context: AgentContext) -> list[StrategyGenome]:
        return [
            StrategyGenome(
                name="dual_momentum_12_1",
                category=self.category,
                hypothesis="Assets with positive 12-month momentum continue outperforming "
                "for 1-month holding periods, excluding most recent month.",
                mathematical_basis="Jegadeesh-Titman momentum factor; skip-month to reduce "
                "short-term reversal noise.",
                asset_class=AssetClass.MULTI_ASSET,
                symbols=["SPY", "QQQ", "IWM"],
                signals=["12_month_momentum", "skip_month"],
                indicators=["momentum_rank"],
                holding_period="21 days",
                entry_rules=["Select asset with highest 12-1 month momentum", "Momentum must be positive"],
                exit_rules=["Monthly rebalance", "Exit when momentum turns negative"],
                risk_model={"max_position_pct": 1.0},
                backtest_template=BacktestTemplate.DUAL_MOMENTUM,
                data_requirements=["daily_prices"],
                parameters={"lookback_months": 12, "skip_months": 1, "holding_days": 21},
                failure_conditions=["Momentum crash during sharp reversals", "High turnover costs"],
                regime_compatibility=[
                    MarketRegime.BULL_MARKET,
                    MarketRegime.RISK_ON,
                    MarketRegime.LOW_VOLATILITY,
                ],
            ),
            StrategyGenome(
                name="spy_200d_trend",
                category=self.category,
                hypothesis="SPY above 200-day moving average indicates bull trend; "
                "stay invested during uptrends, exit during downtrends.",
                mathematical_basis="Classic long-term trend following; 200-day MA as regime filter.",
                asset_class=AssetClass.ETF,
                symbols=["SPY"],
                signals=["price_above_200ma"],
                indicators=["sma_200"],
                holding_period="Until MA crossunder",
                entry_rules=["SPY closes above 200-day SMA"],
                exit_rules=["SPY closes below 200-day SMA"],
                risk_model={"max_position_pct": 1.0},
                backtest_template=BacktestTemplate.MA_TREND,
                data_requirements=["daily_prices"],
                parameters={"ma_window": 200},
                failure_conditions=["Whipsaws in sideways markets", "Late exits in crashes"],
                regime_compatibility=[MarketRegime.BULL_MARKET, MarketRegime.RISK_ON],
            ),
            StrategyGenome(
                name="breakout_20d_high",
                category=self.category,
                hypothesis="Price breakouts above 20-day highs signal continuation.",
                mathematical_basis="Donchian channel breakout.",
                asset_class=AssetClass.ETF,
                symbols=["SPY", "QQQ"],
                signals=["20d_high_breakout"],
                indicators=["donchian_upper"],
                holding_period="Until mean reversion to 20d mean",
                entry_rules=["Close >= 20-day high"],
                exit_rules=["Close < 20-day mean"],
                risk_model={"max_position_pct": 0.5},
                backtest_template=BacktestTemplate.DONCHIAN_BREAKOUT,
                data_requirements=["daily_prices"],
                parameters={"channel_days": 20},
                failure_conditions=["False breakouts in range-bound markets"],
                regime_compatibility=[MarketRegime.BULL_MARKET, MarketRegime.RISK_ON],
            ),
        ]
