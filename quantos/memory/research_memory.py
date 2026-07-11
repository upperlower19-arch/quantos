"""Research memory service — long-term learning from experiments."""

from quantos.models.domain import Experiment, ResearchMemory
from quantos.research.experiments import ExperimentRunner


class ResearchMemoryService:
    """Manages research memory for agent learning and hypothesis refinement."""

    def __init__(self) -> None:
        self._runner = ExperimentRunner()
        self._cache: list[ResearchMemory] = []

    @property
    def memories(self) -> list[ResearchMemory]:
        return list(self._cache)

    def record_experiment(self, experiment: Experiment) -> ResearchMemory:
        memory = self._runner.experiment_to_memory(experiment)
        self._cache.append(memory)
        return memory

    def get_failures(self) -> list[ResearchMemory]:
        return [m for m in self._cache if m.outcome == "rejected"]

    def get_successes(self) -> list[ResearchMemory]:
        return [m for m in self._cache if m.outcome == "accepted"]

    def get_lessons_for_category(self, category: str) -> list[str]:
        return [
            m.lesson
            for m in self._cache
            if m.metadata.get("category") == category and m.lesson
        ]

    def should_avoid_hypothesis(self, hypothesis: str) -> tuple[bool, str]:
        """Check if a similar hypothesis has previously failed."""
        hypothesis_lower = hypothesis.lower()
        for memory in self.get_failures():
            if memory.hypothesis and memory.hypothesis.lower()[:40] in hypothesis_lower:
                return True, memory.lesson
            for word in ("oversold", "momentum", "volatility", "pairs", "earnings"):
                if word in hypothesis_lower and word in memory.hypothesis.lower():
                    if memory.lesson:
                        return True, f"Similar strategy failed: {memory.lesson}"
        return False, ""
