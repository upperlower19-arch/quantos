"""Base agent framework for QuantOS multi-agent architecture."""

from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

import structlog

from quantos.core.enums import AgentRole
from quantos.core.events import DomainEvent

logger = structlog.get_logger()
T = TypeVar("T")


class AgentContext:
    """Shared context passed between agents during an orchestration cycle."""

    def __init__(self) -> None:
        self.data: dict[str, Any] = {}
        self.events: list[DomainEvent] = []

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def emit(self, event: DomainEvent) -> None:
        self.events.append(event)


class BaseAgent(ABC, Generic[T]):
    """Abstract base for all QuantOS agents."""

    role: AgentRole

    def __init__(self) -> None:
        self._log = logger.bind(agent=self.role.value)

    @abstractmethod
    async def run(self, context: AgentContext) -> T:
        """Execute the agent's primary responsibility."""

    async def safe_run(self, context: AgentContext) -> T | None:
        """Run with error isolation — one agent failure must not crash the system."""
        from quantos.system.activity import get_activity_bus

        bus = get_activity_bus()
        agent_name = getattr(self, "role", None)
        label = agent_name.value if agent_name else self.__class__.__name__
        await bus.publish(
            f"{label} started",
            type="agent",
            source=label,
            why=f"{label} executing its cycle responsibility.",
        )
        try:
            self._log.info("agent_start")
            result = await self.run(context)
            self._log.info("agent_complete")
            await bus.publish(
                f"{label} complete",
                type="success",
                source=label,
            )
            return result
        except Exception:
            self._log.exception("agent_failed")
            await bus.publish(
                f"{label} failed",
                type="error",
                source=label,
                why="Agent error isolated — cycle continues.",
            )
            return None
