"""Shared pytest configuration and test-safe defaults."""

import pytest

from quantos.config import clear_settings_cache
from quantos.db.session import reset_engine


@pytest.fixture(autouse=True)
def quantos_test_env(monkeypatch):
    """Isolate tests from production .env — enable explicit dev fallbacks for CI only."""
    monkeypatch.setenv("QUANTOS_ENV", "development")
    monkeypatch.setenv("QUANTOS_DATABASE_URL", "sqlite+aiosqlite:///./.test_quantos.db")
    monkeypatch.setenv("QUANTOS_VECTOR_MEMORY_ENABLED", "false")
    monkeypatch.setenv("QUANTOS_LLM_ENABLED", "false")
    monkeypatch.setenv("QUANTOS_ALLOW_MOCK_DATA", "true")
    monkeypatch.setenv("QUANTOS_ALLOW_RULE_BASED_LLM", "true")
    monkeypatch.setenv("QUANTOS_ALLOW_SIMULATED_EXECUTION", "false")
    monkeypatch.setenv("QUANTOS_EXECUTION_ENABLED", "false")
    clear_settings_cache()
    reset_engine()
    yield
    clear_settings_cache()
    reset_engine()
