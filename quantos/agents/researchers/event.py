"""Event Research Agent."""

from quantos.agents.researchers.base_researcher import BaseResearcher
from quantos.agents.base import AgentContext
from quantos.core.enums import AgentRole, AssetClass, BacktestTemplate, MarketRegime, StrategyCategory
from quantos.models.domain import StrategyGenome


class EventResearcher(BaseResearcher):
    """Studies earnings, economic releases, and market reaction patterns."""

    role = AgentRole.EVENT_RESEARCHER
    category = StrategyCategory.EVENT

    def generate_hypotheses(self, context: AgentContext) -> list[StrategyGenome]:
        return [
            StrategyGenome(
                name="earnings_drift",
                category=self.category,
                hypothesis="Post-earnings announcement drift persists for 5-10 days "
                "after positive surprises.",
                mathematical_basis="SUE (standardized unexpected earnings) > 1σ predicts "
                "positive drift.",
                asset_class=AssetClass.EQUITY,
                symbols=["SPY"],
                signals=["earnings_surprise"],
                entry_rules=["SUE > 1σ after positive earnings"],
                exit_rules=["Hold 7 days"],
                risk_model={"max_position_pct": 0.05},
                backtest_template=BacktestTemplate.NOT_BACKTESTABLE,
                data_requirements=["earnings_calendar", "earnings_surprises", "daily_prices"],
                parameters={"sue_threshold": 1.0, "holding_days": 7, "min_market_cap": 1e9},
                failure_conditions=["Macro headwinds override", "Guidance disappointments"],
                regime_compatibility=[MarketRegime.BULL_MARKET, MarketRegime.RISK_ON],
            ),
            StrategyGenome(
                name="fomc_reversal",
                category=self.category,
                hypothesis="Initial FOMC-day moves often partially reverse within 48 hours.",
                mathematical_basis="Event study of FOMC announcements; fade first-hour move > 0.5%.",
                asset_class=AssetClass.MACRO,
                symbols=["SPY"],
                signals=["fomc_fade"],
                entry_rules=["Fade first-hour move > 0.5% on FOMC day"],
                exit_rules=["Exit within 48 hours"],
                risk_model={"max_position_pct": 0.1},
                backtest_template=BacktestTemplate.NOT_BACKTESTABLE,
                data_requirements=["economic_calendar", "intraday_prices"],
                parameters={"move_threshold": 0.005, "reversal_window_hours": 48},
                failure_conditions=["Surprise rate decisions", "Crisis FOMC meetings"],
                regime_compatibility=[MarketRegime.HIGH_VOLATILITY, MarketRegime.RISK_OFF],
            ),
        ]
