"""Streaming AI assistant — natural language with real evidence."""

import json
from typing import Any, AsyncIterator

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from fastapi.responses import StreamingResponse

from quantos.assistant.context import (
    build_evidence_summary,
    format_context_block,
    gather_assistant_context,
)
from quantos.config import get_settings
from quantos.db.session import get_db
from quantos.research.llm_client import LLMClient
from quantos.system.activity import get_activity_bus

router = APIRouter()

ASSISTANT_SYSTEM = """You are QuantOS, an AI-native quantitative investment operating system.
You collaborate with the user as their quantitative research team.

Rules:
- Always explain reasoning with evidence from the provided context.
- Never invent metrics, trades, or experiments not in context.
- Structure responses: direct answer, reasoning, evidence, suggested actions.
- Be concise but institutional in tone.
- If data is missing, say what is unavailable and why."""


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    evidence: list[dict[str, str]] = Field(default_factory=list)
    suggested_actions: list[str] = Field(default_factory=list)
    used_llm: bool = False


@router.post("/chat", response_model=ChatResponse)
async def chat_sync(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    """Non-streaming chat fallback."""
    context = await gather_assistant_context(db)
    evidence = build_evidence_summary(context)
    answer, actions, used_llm = await _generate_answer(request.message, context)
    bus = get_activity_bus()
    await bus.publish(
        f"Assistant answered: {request.message[:60]}…",
        type="agent",
        source="assistant",
        why="Response built from live backend context.",
    )
    return ChatResponse(answer=answer, evidence=evidence, suggested_actions=actions, used_llm=used_llm)


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """SSE streaming assistant — token chunks + evidence metadata."""
    context = await gather_assistant_context(db)
    evidence = build_evidence_summary(context)
    bus = get_activity_bus()
    await bus.publish(
        f"Assistant query: {request.message[:80]}",
        type="agent",
        source="assistant",
    )

    async def generate() -> AsyncIterator[str]:
        meta = {"type": "meta", "evidence": evidence, "conversation_id": request.conversation_id}
        yield f"data: {json.dumps(meta)}\n\n"

        settings = get_settings()
        client = LLMClient(settings)
        prompt = (
            f"User question: {request.message}\n\n"
            f"Live QuantOS context (use only this evidence):\n{format_context_block(context)}"
        )

        used_llm = False
        if settings.llm_enabled and settings.has_llm:
            try:
                used_llm = True
                async for chunk in client.stream_chat(prompt, ASSISTANT_SYSTEM):
                    yield f"data: {json.dumps({'type': 'token', 'content': chunk})}\n\n"
            except Exception as exc:
                fallback, actions, _ = await _generate_answer(request.message, context)
                yield f"data: {json.dumps({'type': 'token', 'content': fallback})}\n\n"
                yield f"data: {json.dumps({'type': 'actions', 'actions': actions})}\n\n"
                yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
        else:
            answer, actions, _ = await _generate_answer(request.message, context)
            # Simulate streaming for structured responses
            words = answer.split(" ")
            for i in range(0, len(words), 3):
                chunk = " ".join(words[i : i + 3]) + " "
                yield f"data: {json.dumps({'type': 'token', 'content': chunk})}\n\n"
                import asyncio
                await asyncio.sleep(0.02)
            yield f"data: {json.dumps({'type': 'actions', 'actions': actions})}\n\n"

        yield f"data: {json.dumps({'type': 'done', 'used_llm': used_llm})}\n\n"
        await bus.publish(
            "Assistant response complete",
            type="success",
            source="assistant",
            why="Streamed from live context" + (" via LLM" if used_llm else " (evidence mode)"),
        )

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


async def _generate_answer(message: str, context: dict[str, Any]) -> tuple[str, list[str], bool]:
    """Rule-based answer from live context when LLM unavailable."""
    lower = message.lower()
    actions: list[str] = []
    parts: list[str] = []

    market = context.get("market")
    if market and any(w in lower for w in ("market", "regime", "today", "overnight", "explain")):
        parts.append(
            f"**Market regime: {market.get('regime')}** "
            f"(confidence {(market.get('confidence', 0) * 100):.0f}%).\n\n"
            f"{market.get('narrative', '')}"
        )
        if market.get("recommended_strategies"):
            parts.append(f"Recommended: {', '.join(market['recommended_strategies'])}")
        if market.get("strategies_to_avoid"):
            parts.append(f"Avoid: {', '.join(market['strategies_to_avoid'])}")
        actions.extend(["Open Markets workspace", "Run agent cycle"])

    if any(w in lower for w in ("experiment", "research", "hypothesis", "strategy")):
        exps = context.get("experiments", [])
        if exps:
            lines = []
            for e in exps[:6]:
                base = f"• **{e['name']}** — {e['verdict'] or e['status']}"
                if e.get("sharpe") is not None:
                    base += f" (Sharpe {e['sharpe']:.2f})"
                lines.append(base)
            parts.append("**Recent experiments (PostgreSQL):**\n" + "\n".join(lines))
            actions.append("Open Research Lab")
        else:
            parts.append("No experiments in database yet. Run discovery to generate hypotheses.")

    if any(w in lower for w in ("risk", "kill", "exposure")):
        risk = context.get("risk", {})
        ks = risk.get("kill_switch")
        parts.append(
            f"**Risk posture:** {'KILL SWITCH ACTIVE' if ks else 'Normal'}.\n"
            f"Execution mode: {risk.get('execution_mode', 'unknown')}."
        )
        actions.append("Open Risk Center")

    if any(w in lower for w in ("status", "system", "health", "database")):
        system = context.get("system", {})
        comps = system.get("components", {})
        lines = [f"• {k}: **{v.get('status')}** — {v.get('message', '')}" for k, v in comps.items()]
        parts.append("**System status:**\n" + "\n".join(lines))
        actions.append("Open Developer Console")

    if not parts:
        parts.append(
            "I have live access to market regime, experiments, risk posture, and system health. "
            "Ask about today's market, recent research, portfolio risk, or system status."
        )
        actions.extend(["Explain today's market", "Show recent experiments", "What is system status?"])

    parts.append("\n\n*Evidence sourced from live QuantOS APIs — not simulated.*")
    return "\n\n".join(parts), actions[:4], False
