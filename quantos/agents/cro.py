"""Chief Research Officer Agent — directs the research agenda."""

from datetime import datetime, timezone

from quantos.agents.base import AgentContext, BaseAgent
from quantos.core.enums import AgentRole, BacktestTemplate, StrategyLifecycle
from quantos.models.domain import CROReport, ResearchMemory, ResearchReport, StrategyState


class CROAgent(BaseAgent[CROReport]):
    """
    Directs research priorities:
    - What should we investigate?
    - Which researchers are productive?
    - Which strategies are dead?
    - Where are the gaps?
    """

    role = AgentRole.CRO

    async def run(self, context: AgentContext) -> CROReport:
        strategies: list[StrategyState] = context.get("strategies", [])
        reports: list[ResearchReport] = context.get("research_reports", [])
        memories: list[ResearchMemory] = context.get("research_memory", [])

        hypotheses_generated = len(reports) + len(strategies)
        experiments_run = sum(1 for r in reports if r.experiment)
        survived = sum(1 for r in reports if r.verdict == "accepted")
        rejected = sum(1 for r in reports if r.verdict == "rejected")

        # Best discovery
        best_report = None
        best_sharpe = -999.0
        for r in reports:
            if r.experiment and r.experiment.in_sample_result:
                sharpe = r.experiment.in_sample_result.metrics.sharpe_ratio or 0
                if sharpe > best_sharpe:
                    best_sharpe = sharpe
                    best_report = r

        best_discovery = best_report.genome.name if best_report else "None this cycle"
        best_sharpe_val = best_sharpe if best_report else None

        # Research gaps
        gaps = self._identify_gaps(strategies, reports, memories)

        # Dead strategies
        dead = [
            s.genome.name
            for s in strategies
            if s.lifecycle in (StrategyLifecycle.RETIRED, StrategyLifecycle.REJECTED)
        ]

        # Productive researchers (by category of survivors)
        productive = list({
            r.genome.category.value for r in reports if r.verdict == "accepted"
        })

        recommendations = self._generate_recommendations(gaps, reports, memories)

        report = CROReport(
            period=datetime.now(timezone.utc).strftime("%Y-%m"),
            hypotheses_generated=hypotheses_generated,
            experiments_run=experiments_run,
            strategies_survived=survived,
            strategies_rejected=rejected,
            best_discovery=best_discovery,
            best_sharpe=best_sharpe_val,
            research_gaps=gaps,
            productive_researchers=productive,
            dead_strategies=dead,
            recommendations=recommendations,
        )

        context.set("cro_report", report)
        return report

    def _identify_gaps(
        self,
        strategies: list[StrategyState],
        reports: list[ResearchReport],
        memories: list[ResearchMemory],
    ) -> list[str]:
        gaps = []

        # Options strategies lack data
        options_count = sum(
            1 for s in strategies if s.genome.backtest_template == BacktestTemplate.NOT_BACKTESTABLE
        )
        if options_count > 0:
            gaps.append(f"Options strategies ({options_count}) lack IV/options chain data for backtesting")

        # Event strategies
        event_untested = sum(
            1 for s in strategies
            if s.genome.category.value == "event"
            and s.genome.backtest_template == BacktestTemplate.NOT_BACKTESTABLE
        )
        if event_untested > 0:
            gaps.append("Event-driven strategies need earnings calendar and intraday data")

        # High failure rate in a category
        failure_categories: dict[str, int] = {}
        for m in memories:
            if m.outcome == "rejected":
                cat = m.metadata.get("category", "unknown")
                failure_categories[cat] = failure_categories.get(cat, 0) + 1

        for cat, count in failure_categories.items():
            if count >= 3:
                gaps.append(f"High failure rate in {cat} ({count} rejections) — review approach")

        # Low survivor rate
        if reports and sum(1 for r in reports if r.verdict == "accepted") == 0:
            gaps.append("Zero survivors this cycle — consider regime-specific filters")

        if not gaps:
            gaps.append("No critical gaps identified — continue evolutionary search on survivors")

        return gaps

    def _generate_recommendations(
        self,
        gaps: list[str],
        reports: list[ResearchReport],
        memories: list[ResearchMemory],
    ) -> list[str]:
        recs = []

        survivors = [r for r in reports if r.verdict == "accepted"]
        if survivors:
            recs.append(
                f"Run mutation engine on {survivors[0].genome.name} "
                f"(P(edge)={survivors[0].edge_assessment.probability_of_edge:.0%})"
            )

        if any("options" in g.lower() for g in gaps):
            recs.append("Priority: integrate options chain data (Polygon/CBOE)")

        if len(memories) > 20:
            recs.append("Research memory growing — enable pgvector for semantic retrieval")

        marginal = [
            r for r in reports
            if r.edge_assessment and 0.4 < r.edge_assessment.probability_of_edge < 0.6
        ]
        if marginal:
            recs.append(f"{len(marginal)} marginal strategies — run extended OOS before promotion")

        if not recs:
            recs.append("Increase hypothesis generation rate in current regime")

        return recs
