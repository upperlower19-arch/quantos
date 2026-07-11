"""Production readiness and capability status."""

from __future__ import annotations

from enum import Enum
from typing import Any

import httpx

from quantos.config import Settings, get_settings
from quantos.db.session import get_database_status


class CapabilityState(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"
    NOT_CONFIGURED = "not_configured"


def _state(ok: bool, *, configured: bool = True) -> CapabilityState:
    if not configured:
        return CapabilityState.NOT_CONFIGURED
    return CapabilityState.HEALTHY if ok else CapabilityState.UNAVAILABLE


async def check_llm(settings: Settings) -> tuple[CapabilityState, str]:
    if not settings.llm_enabled:
        return CapabilityState.NOT_CONFIGURED, "LLM disabled (QUANTOS_LLM_ENABLED=false)"

    if not settings.has_llm:
        return CapabilityState.UNAVAILABLE, "LLM enabled but missing configuration"

    if settings.llm_provider.lower() == "ollama":
        try:
            base = settings.llm_base_url.rstrip("/")
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{base}/api/tags")
                if resp.status_code == 200:
                    models = [m.get("name", "") for m in resp.json().get("models", [])]
                    if any(settings.llm_model in m for m in models):
                        return CapabilityState.HEALTHY, f"Ollama reachable, model {settings.llm_model}"
                    return (
                        CapabilityState.DEGRADED,
                        f"Ollama reachable but model '{settings.llm_model}' not found. "
                        f"Run: ollama pull {settings.llm_model}",
                    )
                return CapabilityState.UNAVAILABLE, f"Ollama returned HTTP {resp.status_code}"
        except Exception as exc:
            return CapabilityState.UNAVAILABLE, f"Ollama unreachable at {settings.llm_base_url}: {exc}"

    return CapabilityState.HEALTHY, f"{settings.llm_provider} configured"


def check_database(settings: Settings) -> tuple[CapabilityState, str]:
    status = get_database_status()
    if status is None:
        return CapabilityState.UNAVAILABLE, "Database not initialized"

    if not status.connected:
        return CapabilityState.UNAVAILABLE, status.message

    if settings.vector_memory_enabled and settings.is_postgres and not status.pgvector_available:
        return CapabilityState.UNAVAILABLE, "pgvector extension not available"

    if settings.vector_memory_enabled and not settings.is_postgres:
        return CapabilityState.UNAVAILABLE, "Vector memory requires PostgreSQL + pgvector"

    return CapabilityState.HEALTHY, status.message


def check_memory(settings: Settings) -> tuple[CapabilityState, str]:
    if not settings.vector_memory_enabled:
        return CapabilityState.NOT_CONFIGURED, "Vector memory disabled"

    status = get_database_status()
    if status and status.connected and status.pgvector_available:
        return CapabilityState.HEALTHY, "pgvector native similarity search"
    if status and status.connected and settings.is_sqlite:
        return CapabilityState.DEGRADED, "SQLite — pgvector unavailable (development only)"
    return CapabilityState.UNAVAILABLE, "Vector memory not ready"


def check_market_data(settings: Settings) -> tuple[CapabilityState, str]:
    provider = settings.market_data_provider.lower()

    if provider == "polygon":
        if not settings.has_polygon:
            return CapabilityState.UNAVAILABLE, "Polygon selected but not configured (enable + API key)"
        from quantos.data.polygon_provider import PolygonProvider

        ok, msg = PolygonProvider(settings).verify_api_key()
        return CapabilityState.HEALTHY if ok else CapabilityState.UNAVAILABLE, msg

    if provider == "alpaca":
        if not settings.has_alpaca_data:
            return CapabilityState.UNAVAILABLE, "Alpaca selected but not configured"
        return CapabilityState.HEALTHY, "Alpaca market data"

    if provider == "yfinance":
        if settings.is_production:
            return CapabilityState.UNAVAILABLE, "yfinance is not permitted in production"
        return CapabilityState.DEGRADED, "yfinance (development/research only — not institutional grade)"

    return CapabilityState.UNAVAILABLE, f"Unknown provider: {provider}"


def check_macro(settings: Settings) -> tuple[CapabilityState, str]:
    if not settings.fred_enabled:
        return CapabilityState.NOT_CONFIGURED, "FRED disabled"
    if not settings.fred_api_key:
        return CapabilityState.UNAVAILABLE, "FRED enabled but FRED_API_KEY missing"
    return CapabilityState.HEALTHY, "FRED macro data configured"


def check_sentiment(settings: Settings) -> tuple[CapabilityState, str]:
    if not settings.news_enabled:
        return CapabilityState.NOT_CONFIGURED, "News/sentiment disabled"
    if not settings.news_api_key:
        return CapabilityState.UNAVAILABLE, "News enabled but NEWS_API_KEY missing"
    return CapabilityState.HEALTHY, "News API configured"


def check_options(settings: Settings) -> tuple[CapabilityState, str]:
    if not settings.options_enabled:
        return CapabilityState.NOT_CONFIGURED, "Options data disabled"
    if settings.options_provider == "none":
        return CapabilityState.UNAVAILABLE, "No options provider configured"
    return CapabilityState.DEGRADED, f"Options provider: {settings.options_provider}"


def check_broker(settings: Settings) -> tuple[CapabilityState, str]:
    if not settings.execution_enabled:
        return CapabilityState.NOT_CONFIGURED, "Execution disabled (QUANTOS_EXECUTION_ENABLED=false)"

    if settings.has_broker:
        return CapabilityState.HEALTHY, f"Broker: {settings.broker_mode}"

    if settings.allow_simulated_execution:
        return CapabilityState.DEGRADED, "Simulated execution allowed (development only)"

    return CapabilityState.UNAVAILABLE, "Execution enabled but no broker configured"


def check_research_engine(settings: Settings) -> tuple[CapabilityState, str]:
    if settings.backtest_engine == "custom":
        return CapabilityState.HEALTHY, "Custom backtest engine (VectorBT/LEAN not wired)"
    if settings.backtest_engine in ("vectorbt", "lean"):
        return CapabilityState.UNAVAILABLE, f"{settings.backtest_engine} engine not yet integrated"
    return CapabilityState.UNAVAILABLE, f"Unknown engine: {settings.backtest_engine}"


def check_redis(settings: Settings) -> tuple[CapabilityState, str]:
    if not settings.redis_enabled:
        return CapabilityState.NOT_CONFIGURED, "Redis disabled"
    return CapabilityState.DEGRADED, "Redis configured but workers not yet implemented"


async def get_system_status(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()

    db_state, db_msg = check_database(settings)
    mem_state, mem_msg = check_memory(settings)
    llm_state, llm_msg = await check_llm(settings)
    market_state, market_msg = check_market_data(settings)
    broker_state, broker_msg = check_broker(settings)
    research_state, research_msg = check_research_engine(settings)

    components = {
        "database": {"status": db_state.value, "message": db_msg},
        "memory": {"status": mem_state.value, "message": mem_msg},
        "llm": {"status": llm_state.value, "message": llm_msg},
        "market_data": {"status": market_state.value, "message": market_msg},
        "macro": {"status": check_macro(settings)[0].value, "message": check_macro(settings)[1]},
        "sentiment": {
            "status": check_sentiment(settings)[0].value,
            "message": check_sentiment(settings)[1],
        },
        "options": {"status": check_options(settings)[0].value, "message": check_options(settings)[1]},
        "broker": {"status": broker_state.value, "message": broker_msg},
        "research_engine": {"status": research_state.value, "message": research_msg},
        "redis": {"status": check_redis(settings)[0].value, "message": check_redis(settings)[1]},
    }

    config_errors = settings.validate_production_requirements()
    critical = [
        c for c, v in components.items()
        if v["status"] == CapabilityState.UNAVAILABLE.value
        and c in ("database", "memory", "llm", "market_data")
    ]

    overall = "healthy"
    if critical or config_errors:
        overall = "degraded" if settings.is_development else "unhealthy"

    return {
        "status": overall,
        "environment": settings.env,
        "components": components,
        "flags": {
            "allow_mock_data": settings.allow_mock_data,
            "allow_simulated_execution": settings.allow_simulated_execution,
            "allow_random_results": settings.allow_random_results,
            "allow_rule_based_llm": settings.allow_rule_based_llm,
        },
        "config_errors": config_errors,
    }
