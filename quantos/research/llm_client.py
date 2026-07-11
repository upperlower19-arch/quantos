"""LLM client — Ollama, OpenAI, Anthropic with explicit fail-closed behavior."""

import json
import re
from typing import Any

import httpx
import structlog

from quantos.config import Settings, get_settings
from quantos.core.enums import AssetClass, BacktestTemplate, MarketRegime, StrategyCategory
from quantos.core.exceptions import CapabilityUnavailableError
from quantos.models.domain import MarketRegimeState, StrategyGenome

logger = structlog.get_logger()

HYPOTHESIS_SYSTEM_PROMPT = """You are a quantitative research scientist at a top-tier hedge fund.
Given market conditions, generate a testable trading hypothesis and strategy specification.
Respond ONLY with valid JSON matching this schema:
{
  "hypothesis": "string",
  "name": "snake_case_strategy_name",
  "category": "momentum|mean_reversion|volatility|stat_arb",
  "symbols": ["SPY"],
  "backtest_template": "ma_trend|dual_momentum|donchian_breakout|rsi_mean_reversion|vol_regime_fade|pairs_spread",
  "entry_rules": ["rule1"],
  "exit_rules": ["rule1"],
  "holding_period": "string",
  "parameters": {},
  "mathematical_basis": "string"
}
Only propose strategies backtestable with daily equity/ETF data."""


class LLMClient:
    """Provider-agnostic LLM client with structured output parsing."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    async def generate_hypothesis(
        self,
        regime: MarketRegimeState,
        market_data: dict[str, Any],
        memory_context: list[str] | None = None,
    ) -> dict[str, Any]:
        if self._settings.llm_enabled:
            if not self._settings.has_llm:
                raise CapabilityUnavailableError(
                    "LLM enabled but not configured. "
                    "Set QUANTOS_LLM_PROVIDER=ollama and start Ollama, or provide QUANTOS_LLM_API_KEY."
                )
            try:
                return await self._llm_generate(regime, market_data, memory_context)
            except Exception as exc:
                logger.exception("llm_generation_failed")
                raise CapabilityUnavailableError(f"LLM hypothesis generation failed: {exc}") from exc

        if not self._settings.allow_rule_based_llm:
            raise CapabilityUnavailableError(
                "LLM disabled and rule-based fallback not allowed. "
                "Set QUANTOS_LLM_ENABLED=true or QUANTOS_ALLOW_RULE_BASED_LLM=true."
            )

        return self._rule_based_generate(regime, market_data, memory_context)

    async def interpret_results(
        self,
        genome: StrategyGenome,
        sharpe: float,
        max_dd: float,
        regime_analysis: dict,
        failure_analysis: str,
    ) -> str:
        if self._settings.llm_enabled and self._settings.has_llm:
            prompt = (
                f"Strategy: {genome.name}\n"
                f"Hypothesis: {genome.hypothesis}\n"
                f"Sharpe: {sharpe:.2f}, Max DD: {max_dd:.1%}\n"
                f"Regime analysis: {regime_analysis}\n"
                f"Failures: {failure_analysis}\n"
                "Provide a 2-3 sentence research interpretation."
            )
            try:
                return await self._chat(prompt, "You are a quant research scientist interpreting backtest results.")
            except Exception as exc:
                if not self._settings.allow_rule_based_llm:
                    raise CapabilityUnavailableError(f"LLM interpretation failed: {exc}") from exc
                logger.warning("llm_interpretation_failed", error=str(exc))

        if not self._settings.allow_rule_based_llm and self._settings.llm_enabled:
            raise CapabilityUnavailableError("LLM interpretation required but unavailable")

        return self._rule_based_interpretation(sharpe, max_dd, failure_analysis)

    async def _llm_generate(
        self,
        regime: MarketRegimeState,
        market_data: dict[str, Any],
        memory_context: list[str] | None,
    ) -> dict[str, Any]:
        memory_block = ""
        if memory_context:
            memory_block = "\n\nPast similar experiments (avoid repeating failures):\n" + "\n".join(
                f"- {m}" for m in memory_context[:5]
            )

        user_prompt = (
            f"Market regime: {regime.regime.value}\n"
            f"Active regimes: {[r.value for r in regime.active_regimes]}\n"
            f"Indicators: {regime.indicators}\n"
            f"Market data: {market_data}\n"
            f"Narrative: {regime.narrative}"
            f"{memory_block}"
        )

        response = await self._chat(user_prompt, HYPOTHESIS_SYSTEM_PROMPT)
        return self._parse_json(response)

    async def _chat(self, user_prompt: str, system_prompt: str) -> str:
        headers = {"Content-Type": "application/json"}
        if self._settings.llm_api_key:
            headers["Authorization"] = f"Bearer {self._settings.llm_api_key}"

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self._settings.llm_api_base}/chat/completions",
                headers=headers,
                json={
                    "model": self._settings.llm_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.7,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]

    async def stream_chat(self, user_prompt: str, system_prompt: str):
        """Stream tokens from Ollama/OpenAI-compatible chat completions."""
        headers = {"Content-Type": "application/json"}
        if self._settings.llm_api_key:
            headers["Authorization"] = f"Bearer {self._settings.llm_api_key}"

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                f"{self._settings.llm_api_base}/chat/completions",
                headers=headers,
                json={
                    "model": self._settings.llm_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.7,
                    "stream": True,
                },
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    payload = line[6:].strip()
                    if payload == "[DONE]":
                        break
                    try:
                        data = json.loads(payload)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue

    def _parse_json(self, text: str) -> dict[str, Any]:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise ValueError("No JSON found in LLM response")

    def _rule_based_generate(
        self,
        regime: MarketRegimeState,
        market_data: dict[str, Any],
        memory_context: list[str] | None,
    ) -> dict[str, Any]:
        """Deterministic hypothesis generation — only when explicitly allowed."""
        vix = market_data.get("vix", regime.indicators.get("vix", 20))
        momentum = market_data.get("spy_momentum_20d", regime.indicators.get("spy_momentum_20d", 0))

        if vix > 25 and momentum < 0:
            return {
                "hypothesis": "Small-cap mean reversion after volatility spikes "
                "outperforms when broad momentum is negative",
                "name": "iwm_vol_spike_reversion",
                "category": "mean_reversion",
                "symbols": ["IWM"],
                "backtest_template": "rsi_mean_reversion",
                "entry_rules": ["IWM RSI < 30", "VIX > 25"],
                "exit_rules": ["RSI > 60", "Hold 20 days"],
                "holding_period": "20 days",
                "parameters": {"rsi_period": 14, "oversold_threshold": 30, "holding_days": 20},
                "mathematical_basis": "Oversold bounce after vol spike; small caps lag during stress",
            }

        if vix > 25:
            return {
                "hypothesis": "Fading realized volatility spikes on SPY generates positive risk premium",
                "name": "vol_spike_fade",
                "category": "volatility",
                "symbols": ["SPY"],
                "backtest_template": "vol_regime_fade",
                "entry_rules": ["Realized vol z-score > 2.0"],
                "exit_rules": ["Hold 10 days or z-score < 0.5"],
                "holding_period": "10 days",
                "parameters": {"vol_window": 20, "z_entry": 2.0, "z_exit": 0.5, "max_holding_days": 10},
                "mathematical_basis": "Volatility mean-reversion after extreme readings",
            }

        if momentum > 0.03:
            return {
                "hypothesis": "SPY 200-day trend following captures sustained bull market momentum",
                "name": "spy_200d_trend_discovered",
                "category": "momentum",
                "symbols": ["SPY"],
                "backtest_template": "ma_trend",
                "entry_rules": ["SPY > 200-day SMA"],
                "exit_rules": ["SPY < 200-day SMA"],
                "holding_period": "Until MA cross",
                "parameters": {"ma_window": 200},
                "mathematical_basis": "Long-term trend persistence in equity bull markets",
            }

        if momentum < -0.02:
            return {
                "hypothesis": "Pairs spread between SPY and QQQ mean-reverts during risk-off periods",
                "name": "spy_qqq_pairs_riskoff",
                "category": "stat_arb",
                "symbols": ["SPY", "QQQ"],
                "backtest_template": "pairs_spread",
                "entry_rules": ["Spread z-score < -2.0"],
                "exit_rules": ["|z-score| < 0.5"],
                "holding_period": "Until spread normalizes",
                "parameters": {"entry_z": 2.0, "exit_z": 0.5},
                "mathematical_basis": "Relative value reversion between correlated indices",
            }

        return {
            "hypothesis": "Dual momentum across SPY/QQQ/IWM selects persistent relative strength",
            "name": "dual_momentum_discovered",
            "category": "momentum",
            "symbols": ["SPY", "QQQ", "IWM"],
            "backtest_template": "dual_momentum",
            "entry_rules": ["Highest 12-1 month momentum > 0"],
            "exit_rules": ["Monthly rebalance"],
            "holding_period": "21 days",
            "parameters": {"lookback_months": 12, "skip_months": 1, "holding_days": 21},
            "mathematical_basis": "Cross-sectional momentum persistence",
        }

    def _rule_based_interpretation(self, sharpe: float, max_dd: float, failure: str) -> str:
        if sharpe >= 1.0 and abs(max_dd) < 0.20:
            return (
                f"Promising edge detected (Sharpe {sharpe:.2f}). "
                f"Drawdown of {max_dd:.1%} is acceptable. Consider OOS validation and mutation search."
            )
        if sharpe < 0.5:
            return (
                f"Weak or no edge (Sharpe {sharpe:.2f}). "
                f"{failure or 'Strategy should be rejected or fundamentally redesigned.'}"
            )
        return (
            f"Marginal edge (Sharpe {sharpe:.2f}, DD {max_dd:.1%}). "
            f"{failure or 'Requires regime filter or parameter optimization before promotion.'}"
        )


def hypothesis_to_genome(data: dict[str, Any]) -> StrategyGenome:
    """Convert LLM/rule-based hypothesis dict to StrategyGenome."""
    category_map = {
        "momentum": StrategyCategory.MOMENTUM,
        "mean_reversion": StrategyCategory.MEAN_REVERSION,
        "volatility": StrategyCategory.VOLATILITY,
        "stat_arb": StrategyCategory.STAT_ARB,
        "options": StrategyCategory.OPTIONS,
        "event": StrategyCategory.EVENT,
    }
    template_map = {t.value: t for t in BacktestTemplate}

    category = category_map.get(data.get("category", "momentum"), StrategyCategory.MOMENTUM)
    template_str = data.get("backtest_template", "not_backtestable")
    template = template_map.get(template_str, BacktestTemplate.NOT_BACKTESTABLE)

    return StrategyGenome(
        name=data.get("name", "discovered_strategy"),
        category=category,
        hypothesis=data.get("hypothesis", ""),
        mathematical_basis=data.get("mathematical_basis", ""),
        asset_class=AssetClass.ETF,
        symbols=data.get("symbols", ["SPY"]),
        signals=data.get("signals", []),
        entry_rules=data.get("entry_rules", []),
        exit_rules=data.get("exit_rules", []),
        holding_period=data.get("holding_period", ""),
        backtest_template=template,
        parameters=data.get("parameters", {}),
    )
