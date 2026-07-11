"""Application-level singletons."""

from quantos.agents.orchestrator import Orchestrator
from quantos.config import get_settings

orchestrator = Orchestrator(get_settings())


def get_orchestrator() -> Orchestrator:
    return orchestrator
