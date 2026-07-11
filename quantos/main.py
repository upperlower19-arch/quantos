"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

import asyncio
import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from quantos.api.routes import (
    activity,
    agents,
    assistant,
    briefing,
    discovery,
    health,
    market,
    portfolio,
    research,
    risk,
    strategies,
    system,
)
from quantos.api.state import get_orchestrator
from quantos.config import get_settings
from quantos.db.session import init_db
from quantos.system.activity import get_activity_bus

structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    logger_factory=structlog.stdlib.LoggerFactory(),
)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    import structlog

    log = structlog.get_logger()
    settings = get_settings()
    log.info(
        "quantos_starting",
        env=settings.env,
        database_backend="postgresql" if settings.is_postgres else "sqlite",
    )
    config_errors = settings.validate_production_requirements()
    if config_errors and settings.is_production:
        for err in config_errors:
            log.error("config_validation_failed", error=err)
        raise RuntimeError(f"Production configuration invalid: {'; '.join(config_errors)}")

    db_status = await init_db(fail_on_error=settings.is_production or settings.vector_memory_enabled)
    if not db_status.connected:
        log.warning("quantos_degraded_mode", message=db_status.message)

    bus = get_activity_bus()
    await bus.publish("QuantOS online", type="system", source="quantos", why="API started successfully.")

    heartbeat_task = asyncio.create_task(_activity_heartbeat())

    yield

    heartbeat_task.cancel()
    try:
        await heartbeat_task
    except asyncio.CancelledError:
        pass


async def _activity_heartbeat() -> None:
    """Periodic system pulse for the live activity feed."""
    bus = get_activity_bus()
    tick = 0
    while True:
        await asyncio.sleep(30)
        tick += 1
        try:
            from quantos.system.status import get_system_status

            status = await get_system_status()
            healthy = sum(
                1 for c in status.get("components", {}).values() if c.get("status") == "healthy"
            )
            total = len(status.get("components", {}))
            await bus.publish(
                f"System pulse — {healthy}/{total} components healthy",
                type="system",
                source="heartbeat",
                why="Automatic health check every 30 seconds.",
            )
            if tick % 4 == 0:
                try:
                    from quantos.data.aggregator import DataAggregator
                    from quantos.intelligence.regime_engine import RegimeEngine

                    state = DataAggregator().get_market_state()
                    intel = RegimeEngine().analyze(state)
                    await bus.publish(
                        f"Market: {intel.regime.value} ({intel.confidence:.0%} confidence)",
                        type="info",
                        source="market_intelligence",
                        why=intel.narrative[:120] if intel.narrative else "Live regime check.",
                    )
                except Exception:
                    pass
        except Exception:
            pass


app = FastAPI(
    title="QuantOS",
    description="Autonomous quantitative investment intelligence system",
    version="0.4.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, tags=["health"])
app.include_router(system.router, prefix="/system", tags=["system"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["agents"])
app.include_router(strategies.router, prefix="/api/v1/strategies", tags=["strategies"])
app.include_router(portfolio.router, prefix="/api/v1/portfolio", tags=["portfolio"])
app.include_router(risk.router, prefix="/api/v1/risk", tags=["risk"])
app.include_router(research.router, prefix="/api/v1/research", tags=["research"])
app.include_router(market.router, prefix="/api/v1/market", tags=["market"])
app.include_router(briefing.router, prefix="/api/v1/briefing", tags=["briefing"])
app.include_router(activity.router, prefix="/api/v1/activity", tags=["activity"])
app.include_router(assistant.router, prefix="/api/v1/assistant", tags=["assistant"])
app.include_router(discovery.router, prefix="/api/v1/discovery", tags=["discovery"])
