"""System status and production readiness endpoints."""

from fastapi import APIRouter

from quantos.system.status import get_system_status

router = APIRouter()


@router.get("/status")
async def system_status() -> dict:
    """Production readiness — each capability reports healthy, degraded, or unavailable."""
    return await get_system_status()
