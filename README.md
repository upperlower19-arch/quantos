# QuantOS

**Autonomous quantitative investment intelligence system — v0.4**

QuantOS is not a trading bot. It is an AI-native quantitative research firm in software form: hypothesis generation, rigorous backtesting, Bayesian edge assessment, semantic research memory, and regime-aware strategy selection.

## Architecture

```
Market Data (yfinance, FRED) → Regime Engine → Research Scientist
  → Strategy Genome → Backtest → Bayesian Assessment → Memory (pgvector) → CRO → CIO → Risk → Execution
```

```mermaid
flowchart TB
    subgraph Data["Market Intelligence Layer"]
        MP[Market Provider]
        FP[FRED Provider]
        OP[Options Provider]
        DA[Data Aggregator]
        MP --> DA
        FP --> DA
        OP --> DA
    end

    subgraph DB["Institutional Persistence"]
        PG[(PostgreSQL + pgvector)]
        MS[market_states]
        RH[regime_history]
        EX[experiments]
        RM[research_memory]
        DA --> MS
        DA --> RH
    end

    subgraph Research["Research Laboratory"]
        RS[Research Scientist]
        BT[Backtest Engine]
        BR[Bayesian Ranker]
        VS[Vector Memory]
        RS --> BT --> BR --> VS
        VS --> PG
    end

    Data --> RE[Regime Engine] --> RS
```

See [docs/architecture.md](docs/architecture.md) for full system design.

## Quick Start

### Prerequisites

- Python 3.11+
- Docker & Docker Compose (for PostgreSQL + Redis)

### Installation

```bash
cd quantos
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,postgres]"

cp .env.example .env
```

### Database Setup

**Local testing (SQLite — no Docker required):**

```bash
QUANTOS_DATABASE_URL=sqlite+aiosqlite:///./quantos.db
```

**Production research (PostgreSQL + pgvector):**

```bash
docker compose up postgres -d

# In .env:
QUANTOS_DATABASE_URL=postgresql+asyncpg://quantos:quantos@localhost:5432/quantos
```

Tables and pgvector indexes are created automatically at startup. Alembic tracks schema revisions:

```bash
alembic upgrade head
```

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `QUANTOS_DATABASE_URL` | Async database URL | SQLite local file |
| `QUANTOS_FRED_API_KEY` | FRED API key for macro data | (yfinance fallback) |
| `QUANTOS_LLM_ENABLED` | Enable LLM hypothesis generation | `false` |
| `QUANTOS_ENV` | `development` or `production` | `development` |

See `.env.example` for the full list.

### Run API

```bash
uvicorn quantos.main:app --reload --port 8000
```

Health check: `GET http://localhost:8000/health` — reports database backend and pgvector status.

### Run Experiments

```bash
# Single experiment
curl -X POST http://localhost:8000/api/v1/research/experiments/run \
  -H "Content-Type: application/json" \
  -d '{"strategy": "spy_200d_trend"}'

# Autonomous discovery cycle
curl -X POST http://localhost:8000/api/v1/discovery/discover \
  -H "Content-Type: application/json" \
  -d '{"hypotheses": 2}'

# Full agent cycle
curl -X POST http://localhost:8000/api/v1/agents/cycle \
  -H "Content-Type: application/json" \
  -d '{"market_data": {"vix": 18.0, "spy_momentum_20d": 0.05}}'
```

### Example Research Workflow

1. **Observe** — `GET /api/v1/market/state` and `GET /api/v1/market/regime`
2. **Hypothesize** — Research Scientist generates strategy from regime context
3. **Experiment** — Backtest with in-sample / out-of-sample / walk-forward gates
4. **Assess** — Bayesian ranker computes deflated Sharpe, PBO, confidence, rejection reasons
5. **Remember** — Embeddings stored in pgvector for similarity search across past failures
6. **Allocate** — CIO and Risk Governor gate capital deployment

See [docs/research_cycle.md](docs/research_cycle.md).

### Docker (full stack)

```bash
docker compose up --build
```

### Tests

```bash
pytest -v
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health + database/pgvector status |
| GET | `/ready` | Readiness probe |
| GET | `/api/v1/market/state` | Live market snapshot |
| GET | `/api/v1/market/regime` | Regime intelligence + analogs |
| POST | `/api/v1/research/experiments/run` | Run backtest experiment |
| POST | `/api/v1/discovery/discover` | Autonomous alpha discovery |
| POST | `/api/v1/agents/cycle` | Full orchestration cycle |

See [docs/api.md](docs/api.md).

## Documentation

- [Architecture](docs/architecture.md)
- [Database](docs/database.md)
- [Research Cycle](docs/research_cycle.md)
- [API Reference](docs/api.md)

## Core Principles

1. **Survival First** — Capital preservation is the highest priority
2. **Evidence Over Intuition** — Every strategy must pass validation gates
3. **Memory Compounds** — Past failures inform future hypothesis generation
4. **Regime Awareness** — Environment classification drives strategy selection
5. **Institutional Rigor** — Deflated Sharpe, PBO, and walk-forward testing

## Tech Stack

- **Backend**: Python 3.11+, FastAPI, SQLAlchemy async
- **Database**: PostgreSQL 16 + pgvector (SQLite fallback for tests)
- **Quant**: NumPy, Pandas, SciPy, yfinance
- **Macro**: FRED API (optional), yfinance yield proxies
- **Infrastructure**: Docker Compose, Alembic migrations

## License

Proprietary — All rights reserved.
