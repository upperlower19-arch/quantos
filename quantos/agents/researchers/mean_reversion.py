"""Mean Reversion Research Agent."""

from quantos.agents.researchers.base_researcher import BaseResearcher
from quantos.agents.base import AgentContext
from quantos.core.enums import AgentRole, AssetClass, BacktestTemplate, MarketRegime, StrategyCategory
from quantos.models.domain import StrategyGenome


class MeanReversionResearcher(BaseResearcher):
    """Develops statistical reversion, pairs trading, and spread strategies."""

    role = AgentRole.MEAN_REVERSION_RESEARCHER
    category = StrategyCategory.MEAN_REVERSION

    def generate_hypotheses(self, context: AgentContext) -> list[StrategyGenome]:
        return [
            StrategyGenome(
                name="rsi_oversold_bounce",
                category=self.category,
                hypothesis="RSI below 30 on liquid large-caps tends to mean-revert within 5 days.",
                mathematical_basis="RSI(14) oversold with time-based exit.",
                asset_class=AssetClass.ETF,
                symbols=["SPY", "QQQ"],
                signals=["rsi_oversold"],
                indicators=["rsi_14"],
                holding_period="5 days",
                entry_rules=["RSI(14) < 30"],
                exit_rules=["Hold 5 days or RSI > 50"],
                risk_model={"max_position_pct": 0.25},
                backtest_template=BacktestTemplate.RSI_MEAN_REVERSION,
                data_requirements=["daily_prices"],
                parameters={"rsi_period": 14, "oversold_threshold": 30, "holding_days": 5},
                failure_conditions=["Trending bear markets", "Fundamental deterioration"],
                regime_compatibility=[
                    MarketRegime.BEAR_MARKET,
                    MarketRegime.HIGH_VOLATILITY,
                    MarketRegime.RISK_OFF,
                ],
            ),
            StrategyGenome(
                name="pairs_cointegration",
                category=self.category,
                hypothesis="SPY/QQQ spread exhibits temporary divergence that mean-reverts.",
                mathematical_basis="Z-score of price ratio; entry at ±2σ.",
                asset_class=AssetClass.MULTI_ASSET,
                symbols=["SPY", "QQQ"],
                signals=["spread_zscore"],
                indicators=["price_ratio_zscore"],
                holding_period="Until z-score normalizes",
                entry_rules=["Spread z-score < -2.0"],
                exit_rules=["|z-score| < 0.5"],
                risk_model={"max_position_pct": 0.3},
                backtest_template=BacktestTemplate.PAIRS_SPREAD,
                data_requirements=["daily_prices"],
                parameters={"entry_z": 2.0, "exit_z": 0.5},
                failure_conditions=["Structural break in correlation", "Regime change"],
                regime_compatibility=[MarketRegime.LOW_VOLATILITY, MarketRegime.RISK_ON],
            ),
        ]
