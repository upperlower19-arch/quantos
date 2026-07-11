# QuantOS Architecture

## System Overview

QuantOS implements a multi-agent quantitative research platform. Agents collaborate through a shared context bus orchestrated by the `Orchestrator`. Persistent state lives in PostgreSQL; semantic research memory uses pgvector.

## Layers

### 1. Market Intelligence Layer

| Component | Responsibility |
|-----------|----------------|
| `MarketProvider` | Equity snapshots (SPY, QQQ, IWM) via yfinance |
| `OptionsProvider` | VIX, put/call ratio, IV term structure |
| `MacroProvider` | Rates, yield curve — FRED primary, yfinance fallback |
| `FREDProvider` | CPI, unemployment, Fed funds, 10Y/2Y treasury |
| `SentimentProvider` | Fear/greed proxy from VIX and breadth |
| `DataAggregator` | Unified `MarketState` with equities, volatility, rates, inflation, liquidity, sentiment, regime |

Market snapshots and regime classifications are persisted to `market_states` and `regime_history` tables.

### 2. Regime Intelligence

`RegimeEngine` classifies the environment (bull, bear, high vol, risk-on/off) and:

- Finds historical analogs (2008, 2020, 2022, etc.)
- Compares against stored `market_states` snapshots
- Recommends and avoids specific strategy templates

### 3. Research Laboratory

| Component | Responsibility |
|-----------|----------------|
| `ExperimentRunner` | Hypothesis → backtest → verdict lifecycle |
| `BacktestEngine` | In-sample, OOS, walk-forward, Monte Carlo |
| `BayesianRanker` | Deflated Sharpe, PBO, confidence, rejection reasons |
| `EmbeddingEngine` | 8-dim strategy vectors for semantic memory |
| `VectorMemoryStore` | pgvector cosine search (`<=>` operator) with SQLite fallback |
| `ResearchScientistAgent` | Autonomous hypothesis → experiment → interpretation |

### 4. Agent Framework

Ten agents run in a 10-phase cycle:

1. Market Intelligence
2. Strategy Researchers (5 types)
3. Research Scientist / CRO
4. CIO Allocation
5. Risk Governor (override authority)
6. Execution (paper)
7. Learning / Memory

### 5. Persistence

```
PostgreSQL
├── experiments          # Backtest results, edge assessment
├── strategies           # Strategy genomes and lifecycle
├── research_memory      # Insights + embedding_vec (pgvector)
├── strategy_embeddings  # Semantic search corpus
├── market_states        # Historical market snapshots
├── regime_history       # Regime classifications over time
└── agent_cycles         # Orchestrator cycle audit log
```

## Data Flow

```
yfinance/FRED → MarketState → RegimeEngine → AgentContext
                                    ↓
ResearchScientist → BacktestEngine → BayesianRanker
                                    ↓
                          VectorMemoryStore (pgvector)
                                    ↓
                              PostgreSQL
```

## Deployment Modes

| Mode | Database | pgvector | Use Case |
|------|----------|----------|----------|
| Development | SQLite | Python cosine fallback | Local testing |
| Research | PostgreSQL + pgvector | Native HNSW index | Institutional persistence |
| Production | PostgreSQL (required) | Required | `QUANTOS_ENV=production` fails without DB |

## Deferred (v0.5+)

- Live broker integration
- React dashboard
- Autonomous scheduler
- 10k evolutionary search
- Redis caching layer
