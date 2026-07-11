"""Options Research Agent."""

from quantos.agents.researchers.base_researcher import BaseResearcher
from quantos.agents.base import AgentContext
from quantos.core.enums import (
    AgentRole,
    AssetClass,
    BacktestTemplate,
    MarketRegime,
    OptionsStrategyType,
    StrategyCategory,
)
from quantos.models.domain import StrategyGenome


class OptionsResearcher(BaseResearcher):
    """Specializes in covered calls, put selling, spreads, and volatility strategies."""

    role = AgentRole.OPTIONS_RESEARCHER
    category = StrategyCategory.OPTIONS

    def generate_hypotheses(self, context: AgentContext) -> list[StrategyGenome]:
        return [
            StrategyGenome(
                name="covered_call_income",
                category=self.category,
                hypothesis="Selling 30-delta covered calls on stable large-caps generates "
                "consistent income with capped upside.",
                mathematical_basis="Theta decay harvest; 30-delta ≈ 70% probability OTM at expiry.",
                asset_class=AssetClass.OPTIONS,
                symbols=["SPY"],
                signals=["covered_call_30d"],
                entry_rules=["Sell 30-delta call, 30-45 DTE"],
                exit_rules=["Hold to expiry or 50% profit"],
                risk_model={"max_position_pct": 0.1},
                backtest_template=BacktestTemplate.NOT_BACKTESTABLE,
                data_requirements=["options_chain", "underlying_prices", "iv_surface"],
                parameters={"delta_target": 0.30, "dte_min": 30, "dte_max": 45},
                failure_conditions=["Sharp upside moves", "IV crush on earnings"],
                regime_compatibility=[MarketRegime.LOW_VOLATILITY, MarketRegime.BULL_MARKET],
                options_type=OptionsStrategyType.COVERED_CALL,
            ),
            StrategyGenome(
                name="cash_secured_put_wheel",
                category=self.category,
                hypothesis="Selling cash-secured puts at support levels generates premium "
                "income with stock acquisition at discount.",
                mathematical_basis="Put premium collection; entry at technical support + IV rank filter.",
                asset_class=AssetClass.OPTIONS,
                symbols=["SPY"],
                signals=["cash_secured_put"],
                entry_rules=["Sell 25-delta put at support, IV rank > 50"],
                exit_rules=["50% profit or assignment"],
                risk_model={"max_position_pct": 0.1},
                backtest_template=BacktestTemplate.NOT_BACKTESTABLE,
                data_requirements=["options_chain", "support_levels", "iv_rank"],
                parameters={"delta_target": 0.25, "iv_rank_min": 50, "dte_min": 30},
                failure_conditions=["Gap-down through support", "Sector-wide selloff"],
                regime_compatibility=[MarketRegime.BULL_MARKET, MarketRegime.RISK_ON],
                options_type=OptionsStrategyType.CASH_SECURED_PUT,
            ),
            StrategyGenome(
                name="calendar_spread_vol",
                category=self.category,
                hypothesis="Calendar spreads profit from IV term structure when front-month "
                "IV exceeds back-month.",
                mathematical_basis="Long back-month / short front-month vega-positive calendar.",
                asset_class=AssetClass.OPTIONS,
                symbols=["SPY"],
                signals=["iv_term_structure"],
                entry_rules=["Front-month IV > back-month by 5+ vol points"],
                exit_rules=["50% profit or 21 DTE"],
                risk_model={"max_position_pct": 0.05},
                backtest_template=BacktestTemplate.NOT_BACKTESTABLE,
                data_requirements=["options_chain", "iv_term_structure"],
                parameters={"front_dte": 14, "back_dte": 45, "iv_spread_min": 0.05},
                failure_conditions=["Volatility crush", "Large directional moves"],
                regime_compatibility=[MarketRegime.HIGH_VOLATILITY],
                options_type=OptionsStrategyType.CALENDAR_SPREAD,
            ),
        ]
