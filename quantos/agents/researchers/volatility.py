"""Volatility Research Agent."""

from quantos.agents.researchers.base_researcher import BaseResearcher
from quantos.agents.base import AgentContext
from quantos.core.enums import AgentRole, AssetClass, BacktestTemplate, MarketRegime, StrategyCategory
from quantos.models.domain import StrategyGenome


class VolatilityResearcher(BaseResearcher):
    """Studies implied vs realized volatility and volatility risk premium."""

    role = AgentRole.VOLATILITY_RESEARCHER
    category = StrategyCategory.VOLATILITY

    def generate_hypotheses(self, context: AgentContext) -> list[StrategyGenome]:
        return [
            StrategyGenome(
                name="vol_regime_switch",
                category=self.category,
                hypothesis="Realized volatility mean-reverts after extreme spikes; "
                "fade vol spikes above 2σ.",
                mathematical_basis="20-day realized vol z-score; buy after spike.",
                asset_class=AssetClass.ETF,
                symbols=["SPY"],
                signals=["realized_vol_zscore"],
                indicators=["realized_vol_20d", "vol_zscore"],
                holding_period="10 days max",
                entry_rules=["Realized vol z-score > 2.0"],
                exit_rules=["Hold 10 days or z-score < 0.5"],
                risk_model={"max_position_pct": 0.5},
                backtest_template=BacktestTemplate.VOL_REGIME_FADE,
                data_requirements=["daily_prices"],
                parameters={"vol_window": 20, "z_entry": 2.0, "z_exit": 0.5, "max_holding_days": 10},
                failure_conditions=["Sustained crisis periods", "Structural vol shift"],
                regime_compatibility=[MarketRegime.HIGH_VOLATILITY, MarketRegime.RISK_OFF],
            ),
        ]
