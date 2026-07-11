"""Agent orchestrator — coordinates the QuantOS multi-agent research cycle."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import structlog

from quantos.agents.base import AgentContext, BaseAgent
from quantos.agents.cio import CIOAgent
from quantos.agents.cro import CROAgent
from quantos.agents.execution import ExecutionEngine
from quantos.agents.learning import LearningAgent
from quantos.agents.market_intelligence import MarketIntelligenceAgent
from quantos.agents.researchers.event import EventResearcher
from quantos.agents.researchers.mean_reversion import MeanReversionResearcher
from quantos.agents.researchers.momentum import MomentumResearcher
from quantos.agents.researchers.options import OptionsResearcher
from quantos.agents.researchers.volatility import VolatilityResearcher
from quantos.agents.risk_governor import RiskGovernorAgent
from quantos.config import Settings, get_settings
from quantos.core.events import DomainEvent
from quantos.models.domain import MarketRegimeState, PortfolioState, RiskAssessment
from quantos.research.pipeline import ResearchPipeline
from quantos.research.scientist_agent import ResearchScientistAgent

logger = structlog.get_logger()


@dataclass
class CycleResult:
    """Result of a complete orchestration cycle."""

    cycle_id: str
    started_at: datetime
    completed_at: datetime | None = None
    regime_state: MarketRegimeState | None = None
    risk_assessment: RiskAssessment | None = None
    allocations: dict[str, float] = field(default_factory=dict)
    events: list[DomainEvent] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class Orchestrator:
    """
    Coordinates the full QuantOS agent cycle:

    1. Market Intelligence → regime assessment
    2. Research Scientist → autonomous hypothesis discovery
    3. Static Researchers → seed strategy hypotheses
    4. Research Pipeline → validation
    5. CRO → research agenda report
    6. Risk Governor → pre-allocation risk check
    7. CIO → capital allocation
    8. Risk Governor → post-allocation approval
    9. Execution Engine → trade execution
    10. Learning Agent → post-trade analysis
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._log = logger.bind(component="orchestrator")

        self.market_intelligence = MarketIntelligenceAgent()
        self.researchers: list[BaseAgent] = [
            MomentumResearcher(),
            MeanReversionResearcher(),
            OptionsResearcher(),
            VolatilityResearcher(),
            EventResearcher(),
        ]
        self.research_pipeline = ResearchPipeline(self._settings)
        self.scientist = ResearchScientistAgent(self._settings)
        self.cro = CROAgent()
        self.risk_governor = RiskGovernorAgent(self._settings)
        self.cio = CIOAgent()
        self.execution = ExecutionEngine(
            broker_mode=self._settings.broker_mode,
            settings=self._settings,
        )
        self.learning = LearningAgent()

    async def run_cycle(self, market_data: dict[str, Any] | None = None) -> CycleResult:
        """Execute one full research → allocate → execute → learn cycle."""
        import uuid

        cycle_id = str(uuid.uuid4())[:8]
        started_at = datetime.now(timezone.utc)
        context = AgentContext()
        errors: list[str] = []

        if market_data:
            context.set("market_data", market_data)

        context.set("portfolio", PortfolioState(total_value=1_000_000, cash=200_000))
        context.set("strategies", [])

        self._log.info("cycle_start", cycle_id=cycle_id)

        # Phase 1: Market Intelligence
        regime_state = await self.market_intelligence.safe_run(context)

        # Phase 2: Autonomous Research Scientist
        context.set("hypotheses_per_cycle", 1)
        context.set("research_memory", [])
        research_reports = await self.scientist.safe_run(context)
        if research_reports:
            for report in research_reports:
                if report.genome:
                    strategies = context.get("strategies", [])
                    from quantos.core.enums import StrategyLifecycle
                    from quantos.models.domain import StrategyState

                    strategies.append(
                        StrategyState(
                            genome=report.genome,
                            lifecycle=StrategyLifecycle.HYPOTHESIS,
                            confidence_score=report.edge_assessment.probability_of_edge
                            if report.edge_assessment
                            else 0.3,
                        )
                    )
                    context.set("strategies", strategies)

        # Phase 3: Seed Strategy Researchers
        for researcher in self.researchers:
            await researcher.safe_run(context)

        # Phase 4: Risk Pre-Check (survival first — skip research if halted)
        risk_pre = await self.risk_governor.safe_run(context)
        if risk_pre and risk_pre.kill_switch_active:
            return self._build_result(
                cycle_id, started_at, context, regime_state, risk_pre, errors
            )

        # Phase 5: Research Pipeline Validation (evidence-backed)
        strategies = context.get("strategies", [])
        if strategies:
            validated = await self.research_pipeline.validate_batch(strategies)
            context.set("strategies", validated)

        # Phase 6: CRO Research Report
        await self.cro.safe_run(context)

        # Phase 7: CIO Allocation
        if risk_pre:
            context.set("risk_exposure_multiplier", risk_pre.exposure_multiplier)
        allocations = await self.cio.safe_run(context)

        # Phase 8: Risk Post-Check (with proposed allocations)
        risk_post = await self.risk_governor.safe_run(context)

        # Phase 9: Execution (only if approved)
        if risk_post and risk_post.verdict.value in ("approved", "reduced"):
            await self.execution.safe_run(context)

        # Phase 10: Learning
        await self.learning.safe_run(context)

        completed_at = datetime.now(timezone.utc)
        self._log.info("cycle_complete", cycle_id=cycle_id, duration_s=(completed_at - started_at).total_seconds())

        return CycleResult(
            cycle_id=cycle_id,
            started_at=started_at,
            completed_at=completed_at,
            regime_state=regime_state,
            risk_assessment=risk_post,
            allocations={str(k): v for k, v in (allocations or {}).items()},
            events=context.events,
        )

    def _build_result(
        self,
        cycle_id: str,
        started_at: datetime,
        context: AgentContext,
        regime_state: MarketRegimeState | None,
        risk_assessment: RiskAssessment | None,
        errors: list[str],
    ) -> CycleResult:
        return CycleResult(
            cycle_id=cycle_id,
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
            regime_state=regime_state,
            risk_assessment=risk_assessment,
            events=context.events,
            errors=errors,
        )
