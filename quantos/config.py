"""Central configuration for QuantOS."""

from functools import lru_cache

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="QUANTOS_",
        case_sensitive=False,
        populate_by_name=True,
        extra="ignore",
    )

    # Application runtime
    env: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    host: str = Field(default="0.0.0.0", validation_alias=AliasChoices("HOST", "API_HOST"))
    port: int = Field(default=8000, validation_alias=AliasChoices("PORT", "API_PORT"))

    # LLM research scientist
    llm_enabled: bool = False
    llm_provider: str = "openai"  # ollama | openai | anthropic
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = "https://api.openai.com/v1"

    # Database — PostgreSQL required for production-style deployments
    database_url: str = "postgresql+asyncpg://quantos:quantos@localhost:5432/quantos"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    vector_memory_enabled: bool = True

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    redis_enabled: bool = False

    # Market data providers
    market_data_provider: str = "yfinance"  # yfinance | polygon | alpaca
    yfinance_enabled: bool = True
    polygon_enabled: bool = False
    polygon_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("POLYGON_API_KEY", "QUANTOS_POLYGON_API_KEY"),
    )
    alpaca_enabled: bool = False
    alpaca_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("ALPACA_API_KEY", "QUANTOS_ALPACA_API_KEY"),
    )
    alpaca_secret_key: str = Field(
        default="",
        validation_alias=AliasChoices("ALPACA_SECRET_KEY", "QUANTOS_ALPACA_SECRET_KEY"),
    )

    # Macro
    fred_enabled: bool = False
    fred_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("FRED_API_KEY", "QUANTOS_FRED_API_KEY"),
    )

    # News / sentiment
    news_enabled: bool = False
    news_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("NEWS_API_KEY", "QUANTOS_NEWS_API_KEY"),
    )

    # Options
    options_enabled: bool = False
    options_provider: str = "none"

    # Research scientist
    hypotheses_per_cycle: int = 2
    mutation_generations: int = 3
    mutations_per_generation: int = 4
    min_edge_probability: float = 0.55

    # Backtesting
    backtest_engine: str = "custom"  # custom | vectorbt | lean
    backtest_start_date: str = "2005-01-01"
    backtest_end_date: str = ""
    oos_split: float = 0.70
    walk_forward_enabled: bool = True
    monte_carlo_iterations: int = 1000
    min_walk_forward_windows: int = 4
    data_cache_dir: str = "data/cache"

    # Strategy acceptance
    min_sharpe_ratio: float = 1.0
    min_sortino_ratio: float = 1.0
    min_trades: int = 30
    max_drawdown_pct: float = 0.20
    max_turnover: float = 5.0
    min_out_of_sample_months: int = 6

    # Risk governor
    max_daily_loss_pct: float = Field(default=0.02, description="2% max daily loss")
    max_weekly_loss_pct: float = Field(default=0.05, description="5% max weekly loss")
    max_portfolio_drawdown_pct: float = Field(default=0.15, description="15% max drawdown")
    max_single_strategy_allocation_pct: float = Field(
        default=0.15, description="15% max per strategy"
    )
    max_portfolio_leverage: float = Field(default=1.0, description="No leverage by default")
    kill_switch_enabled: bool = True

    # Portfolio / CIO
    initial_capital: float = 100_000.0
    target_volatility: float = 0.12
    max_number_of_strategies: int = 10
    target_strategy_count_min: int = 10
    target_strategy_count_max: int = 20
    rebalance_interval_hours: int = 24

    # Broker / execution
    execution_enabled: bool = False
    broker_mode: str = "paper"
    broker_api_key: str = ""
    alpaca_trading_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("ALPACA_TRADING_API_KEY", "QUANTOS_ALPACA_TRADING_API_KEY"),
    )
    alpaca_trading_secret_key: str = Field(
        default="",
        validation_alias=AliasChoices(
            "ALPACA_TRADING_SECRET_KEY", "QUANTOS_ALPACA_TRADING_SECRET_KEY"
        ),
    )
    ibkr_enabled: bool = False

    # Logging / monitoring
    metrics_enabled: bool = True
    health_check_enabled: bool = True
    audit_log_enabled: bool = True

    # Development / fail-closed flags
    allow_mock_data: bool = False
    allow_simulated_execution: bool = False
    allow_random_results: bool = False
    allow_rule_based_llm: bool = False

    @field_validator("backtest_end_date", mode="before")
    @classmethod
    def default_backtest_end_date(cls, value: str | None) -> str:
        if not value:
            return "2025-12-31"
        return value

    @property
    def api_host(self) -> str:
        return self.host

    @property
    def api_port(self) -> int:
        return self.port

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def is_development(self) -> bool:
        return self.env == "development"

    @property
    def has_llm(self) -> bool:
        if not self.llm_enabled:
            return False
        if self.llm_provider.lower() == "ollama":
            return True
        return bool(self.llm_api_key)

    @property
    def llm_api_base(self) -> str:
        """Normalize base URL for OpenAI-compatible clients (including Ollama)."""
        base = self.llm_base_url.rstrip("/")
        if self.llm_provider.lower() == "ollama" and not base.endswith("/v1"):
            return f"{base}/v1"
        return base

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def has_fred(self) -> bool:
        return self.fred_enabled and bool(self.fred_api_key)

    @property
    def has_polygon(self) -> bool:
        return self.polygon_enabled and bool(self.polygon_api_key)

    @property
    def has_alpaca_data(self) -> bool:
        return self.alpaca_enabled and bool(self.alpaca_api_key) and bool(self.alpaca_secret_key)

    @property
    def has_news(self) -> bool:
        return self.news_enabled and bool(self.news_api_key)

    @property
    def has_broker(self) -> bool:
        if not self.execution_enabled:
            return False
        if self.broker_mode == "alpaca":
            return bool(self.alpaca_trading_api_key) and bool(self.alpaca_trading_secret_key)
        if self.broker_mode == "ibkr":
            return self.ibkr_enabled
        return False

    @property
    def sync_database_url(self) -> str:
        return self.database_url.replace("+asyncpg", "").replace("+aiosqlite", "")

    def validate_production_requirements(self) -> list[str]:
        """Return list of configuration errors for production-style operation."""
        errors: list[str] = []
        if not self.is_postgres:
            errors.append("database: PostgreSQL required (QUANTOS_DATABASE_URL)")
        if self.vector_memory_enabled and not self.is_postgres:
            errors.append("memory: pgvector requires PostgreSQL")
        if self.llm_enabled and not self.has_llm:
            errors.append("llm: enabled but not configured")
        if self.fred_enabled and not self.fred_api_key:
            errors.append("macro: FRED enabled but FRED_API_KEY missing")
        if self.polygon_enabled and not self.polygon_api_key:
            errors.append("market_data: Polygon enabled but POLYGON_API_KEY missing")
        if self.news_enabled and not self.news_api_key:
            errors.append("sentiment: news enabled but NEWS_API_KEY missing")
        if self.execution_enabled and not self.has_broker and not self.allow_simulated_execution:
            errors.append("broker: execution enabled but no broker configured")
        if self.market_data_provider == "yfinance" and self.is_production:
            errors.append("market_data: yfinance is not a production provider")
        return errors


def clear_settings_cache() -> None:
    get_settings.cache_clear()


@lru_cache
def get_settings() -> Settings:
    return Settings()
