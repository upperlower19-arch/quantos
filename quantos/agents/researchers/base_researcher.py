"""Base class for strategy research agents."""

from abc import abstractmethod
from uuid import UUID

from quantos.agents.base import AgentContext, BaseAgent
from quantos.core.enums import StrategyCategory, StrategyLifecycle
from quantos.core.events import StrategyProposalEvent
from quantos.models.domain import StrategyGenome, StrategyState


class BaseResearcher(BaseAgent[list[StrategyState]]):
    """Specialized researcher that proposes and tests strategy hypotheses."""

    category: StrategyCategory

    async def run(self, context: AgentContext) -> list[StrategyState]:
        existing: list[StrategyState] = context.get("strategies", [])
        regime_state = context.get("regime_state")

        proposals = self.generate_hypotheses(context)
        new_strategies: list[StrategyState] = []

        for proposal in proposals:
            if self._is_duplicate(proposal, existing):
                continue

            state = StrategyState(
                genome=proposal,
                lifecycle=StrategyLifecycle.HYPOTHESIS,
                confidence_score=0.3,
            )
            new_strategies.append(state)
            context.emit(
                StrategyProposalEvent(
                    source=self.role,
                    strategy_id=proposal.id,
                    name=proposal.name,
                    hypothesis=proposal.hypothesis,
                    category=proposal.category.value,
                    parameters=proposal.parameters,
                )
            )

        all_strategies = existing + new_strategies
        context.set("strategies", all_strategies)
        return new_strategies

    @abstractmethod
    def generate_hypotheses(self, context: AgentContext) -> list[StrategyGenome]:
        """Generate new strategy hypotheses based on market conditions."""

    def _is_duplicate(self, proposal: StrategyGenome, existing: list[StrategyState]) -> bool:
        for s in existing:
            if s.genome.name == proposal.name and s.genome.category == proposal.category:
                return True
        return False
