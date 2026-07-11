"""QuantOS exception hierarchy."""


class QuantOSError(Exception):
    """Base exception for QuantOS."""


class RiskViolationError(QuantOSError):
    """Raised when a risk limit would be breached."""


class KillSwitchActiveError(QuantOSError):
    """Raised when the portfolio kill switch is active."""


class StrategyValidationError(QuantOSError):
    """Raised when a strategy fails validation gates."""


class ExecutionDeniedError(QuantOSError):
    """Raised when execution is denied by risk or CIO."""


class CapabilityUnavailableError(QuantOSError):
    """Raised when a required production capability is not available."""


class AgentError(QuantOSError):
    """Raised when an agent encounters an unrecoverable error."""
