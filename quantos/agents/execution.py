"""Execution Engine — broker integration and order management."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from quantos.agents.base import AgentContext, BaseAgent
from quantos.core.enums import AgentRole, OrderStatus
from quantos.core.events import TradeExecutedEvent
from quantos.core.exceptions import CapabilityUnavailableError, ExecutionDeniedError
from quantos.config import Settings, get_settings
from quantos.models.domain import TradeSignal


@dataclass
class Order:
    id: UUID = field(default_factory=uuid4)
    strategy_id: UUID = field(default_factory=uuid4)
    symbol: str = ""
    side: str = ""
    quantity: float = 0.0
    status: OrderStatus = OrderStatus.PENDING
    fill_price: float | None = None
    slippage_bps: float = 0.0
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    filled_at: datetime | None = None


class ExecutionEngine(BaseAgent[list[Order]]):
    """
    Handles broker integration, order management, slippage optimization,
    and position monitoring. Never executes without strategy + risk approval.
    """

    role = AgentRole.EXECUTION

    def __init__(self, broker_mode: str = "paper", settings: Settings | None = None) -> None:
        super().__init__()
        self._settings = settings or get_settings()
        self._broker_mode = broker_mode
        self._orders: list[Order] = []

    @property
    def orders(self) -> list[Order]:
        return list(self._orders)

    async def run(self, context: AgentContext) -> list[Order]:
        if not self._settings.execution_enabled:
            self._log.info("execution_disabled")
            context.set("execution_status", "not_configured")
            return []

        signals: list[TradeSignal] = context.get("trade_signals", [])
        execution_allowed: bool = context.get("execution_allowed", False)
        risk_multiplier: float = context.get("risk_exposure_multiplier", 1.0)

        if not execution_allowed:
            self._log.warning("execution_blocked_by_risk")
            return []

        filled_orders: list[Order] = []

        for signal in signals:
            if signal.confidence < 0.5:
                self._log.info(
                    "signal_skipped_low_confidence",
                    symbol=signal.symbol,
                    confidence=signal.confidence,
                )
                continue

            try:
                order = await self._execute_signal(signal, risk_multiplier)
                filled_orders.append(order)
                context.emit(
                    TradeExecutedEvent(
                        source=self.role,
                        order_id=order.id,
                        strategy_id=signal.strategy_id,
                        symbol=signal.symbol,
                        side=signal.side,
                        quantity=order.quantity,
                        fill_price=order.fill_price or 0.0,
                        slippage_bps=order.slippage_bps,
                    )
                )
            except ExecutionDeniedError as e:
                self._log.warning("execution_denied", symbol=signal.symbol, reason=str(e))

        context.set("executed_orders", filled_orders)
        return filled_orders

    async def _execute_signal(self, signal: TradeSignal, risk_multiplier: float) -> Order:
        adjusted_qty = signal.quantity * risk_multiplier

        if adjusted_qty <= 0:
            raise ExecutionDeniedError("Zero quantity after risk adjustment")

        order = Order(
            strategy_id=signal.strategy_id,
            symbol=signal.symbol,
            side=signal.side,
            quantity=adjusted_qty,
            status=OrderStatus.SUBMITTED,
        )

        # Real broker integration (Alpaca/IBKR) — not yet wired
        if not self._settings.allow_simulated_execution:
            raise CapabilityUnavailableError(
                "Execution requires a real broker. "
                "Configure Alpaca/IBKR or set QUANTOS_EXECUTION_ENABLED=false."
            )

        fill_price, slippage_bps = self._simulate_fill(signal)
        order.fill_price = fill_price
        order.slippage_bps = slippage_bps
        order.status = OrderStatus.FILLED
        order.filled_at = datetime.now(timezone.utc)

        self._orders.append(order)
        self._log.info(
            "order_filled",
            order_id=str(order.id),
            symbol=order.symbol,
            side=order.side,
            quantity=order.quantity,
            fill_price=fill_price,
            mode=self._broker_mode,
        )
        return order

    def _simulate_fill(self, signal: TradeSignal) -> tuple[float, float]:
        """Simulate fill with realistic slippage model."""
        base_price = signal.metadata.get("last_price", 100.0)
        slippage_bps = 2.0 + (1.0 - signal.confidence) * 8.0  # 2-10 bps
        slippage_factor = slippage_bps / 10_000

        if signal.side == "buy":
            fill_price = base_price * (1 + slippage_factor)
        else:
            fill_price = base_price * (1 - slippage_factor)

        return fill_price, slippage_bps
