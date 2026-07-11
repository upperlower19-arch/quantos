"""Risk Governor Agent — highest authority in QuantOS."""

from quantos.agents.base import AgentContext, BaseAgent
from quantos.config import Settings, get_settings
from quantos.core.enums import AgentRole, RiskVerdict
from quantos.core.events import RiskDecisionEvent
from quantos.models.domain import PortfolioState, RiskAssessment, RiskLimits


class RiskGovernorAgent(BaseAgent[RiskAssessment]):
    """
    Controls position sizing, portfolio exposure, leverage, drawdowns,
    correlation risk, and tail risk. Can override every other agent.
    """

    role = AgentRole.RISK_GOVERNOR

    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__()
        self._settings = settings or get_settings()
        self._limits = RiskLimits(
            max_daily_loss_pct=self._settings.max_daily_loss_pct,
            max_weekly_loss_pct=self._settings.max_weekly_loss_pct,
            max_portfolio_drawdown_pct=self._settings.max_portfolio_drawdown_pct,
            max_single_strategy_allocation_pct=self._settings.max_single_strategy_allocation_pct,
            max_portfolio_leverage=self._settings.max_portfolio_leverage,
            kill_switch_enabled=self._settings.kill_switch_enabled,
        )
        self._kill_switch_active = False

    @property
    def kill_switch_active(self) -> bool:
        return self._kill_switch_active

    async def run(self, context: AgentContext) -> RiskAssessment:
        portfolio: PortfolioState = context.get("portfolio", PortfolioState())
        proposed_allocations: dict[str, float] = context.get("proposed_allocations", {})
        proposed_signals = context.get("trade_signals", [])

        violations: list[str] = []
        exposure_multiplier = 1.0
        verdict = RiskVerdict.APPROVED

        # Kill switch — portfolio survival
        if self._kill_switch_active:
            assessment = RiskAssessment(
                verdict=RiskVerdict.KILL_SWITCH,
                exposure_multiplier=0.0,
                reason="Portfolio kill switch is active.",
                kill_switch_active=True,
            )
            context.set("risk_assessment", assessment)
            return assessment

        # Daily loss limit
        if portfolio.total_value > 0:
            daily_loss_pct = abs(min(0, portfolio.daily_pnl)) / portfolio.total_value
            if daily_loss_pct >= self._limits.max_daily_loss_pct:
                violations.append(
                    f"Daily loss {daily_loss_pct:.2%} exceeds limit "
                    f"{self._limits.max_daily_loss_pct:.2%}"
                )
                exposure_multiplier = min(exposure_multiplier, 0.25)

        # Weekly loss limit
        if portfolio.total_value > 0:
            weekly_loss_pct = abs(min(0, portfolio.weekly_pnl)) / portfolio.total_value
            if weekly_loss_pct >= self._limits.max_weekly_loss_pct:
                violations.append(
                    f"Weekly loss {weekly_loss_pct:.2%} exceeds limit "
                    f"{self._limits.max_weekly_loss_pct:.2%}"
                )
                exposure_multiplier = min(exposure_multiplier, 0.0)
                verdict = RiskVerdict.BLOCKED

        # Drawdown limit
        if portfolio.current_drawdown >= self._limits.max_portfolio_drawdown_pct:
            violations.append(
                f"Drawdown {portfolio.current_drawdown:.2%} exceeds limit "
                f"{self._limits.max_portfolio_drawdown_pct:.2%}"
            )
            if self._limits.kill_switch_enabled:
                self._kill_switch_active = True
                verdict = RiskVerdict.KILL_SWITCH
                exposure_multiplier = 0.0
            else:
                exposure_multiplier = min(exposure_multiplier, 0.1)
                verdict = RiskVerdict.REDUCED

        # Leverage check
        if portfolio.leverage > self._limits.max_portfolio_leverage:
            violations.append(
                f"Leverage {portfolio.leverage:.2f}x exceeds limit "
                f"{self._limits.max_portfolio_leverage:.2f}x"
            )
            verdict = RiskVerdict.BLOCKED
            exposure_multiplier = 0.0

        # Single strategy concentration
        for strategy_id, allocation in proposed_allocations.items():
            if allocation > self._limits.max_single_strategy_allocation_pct:
                violations.append(
                    f"Strategy {strategy_id} allocation {allocation:.2%} exceeds "
                    f"limit {self._limits.max_single_strategy_allocation_pct:.2%}"
                )
                verdict = RiskVerdict.REDUCED

        # Block execution if no signals approved
        if proposed_signals and verdict == RiskVerdict.BLOCKED:
            context.set("execution_allowed", False)

        if violations and verdict == RiskVerdict.APPROVED:
            verdict = RiskVerdict.REDUCED

        assessment = RiskAssessment(
            verdict=verdict,
            exposure_multiplier=exposure_multiplier,
            reason="; ".join(violations) if violations else "All risk checks passed.",
            violations=violations,
            kill_switch_active=self._kill_switch_active,
        )

        context.set("risk_assessment", assessment)
        context.set("execution_allowed", verdict in (RiskVerdict.APPROVED, RiskVerdict.REDUCED))
        context.emit(
            RiskDecisionEvent(
                source=self.role,
                verdict=verdict,
                reason=assessment.reason,
                exposure_multiplier=exposure_multiplier,
            )
        )
        return assessment

    def activate_kill_switch(self, reason: str) -> None:
        """Manually activate kill switch — emergency portfolio protection."""
        self._kill_switch_active = True
        self._log.warning("kill_switch_activated", reason=reason)

    def deactivate_kill_switch(self) -> None:
        """Deactivate kill switch after manual review."""
        self._kill_switch_active = False
        self._log.info("kill_switch_deactivated")
