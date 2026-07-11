# Database Setup

## Configuration

QuantOS reads `QUANTOS_DATABASE_URL` from `.env` via pydantic-settings:

```bash
# SQLite (local testing)
QUANTOS_DATABASE_URL=sqlite+aiosqlite:///./quantos.db

# PostgreSQL (production research)
QUANTOS_DATABASE_URL=postgresql+asyncpg://quantos:quantos@localhost:5432/quantos
```

Settings helpers in `quantos/config.py`:

- `is_postgres` — True when URL starts with `postgresql`
- `is_sqlite` — True for SQLite fallback
- `sync_database_url` — Sync URL for Alembic

## Docker PostgreSQL

```bash
docker compose up postgres -d
```

Uses `pgvector/pgvector:pg16` image with extension pre-installed.

## Startup Initialization

On FastAPI startup (`quantos/main.py` lifespan):

1. Verify database connection (`quantos/db/connection.py`)
2. Create tables via SQLAlchemy metadata (`quantos/db/migrate.py`)
3. Enable pgvector extension (PostgreSQL only)
4. Add `embedding_vec vector(8)` columns and HNSW indexes

Startup fails in `QUANTOS_ENV=production` if PostgreSQL is unreachable.

## Schema

### Core Tables

| Table | Purpose |
|-------|---------|
| `experiments` | Research experiment results, edge assessment, rejection reasons |
| `strategies` | Strategy genomes and lifecycle state |
| `research_memory` | Research insights with JSON + vector embeddings |
| `strategy_embeddings` | Semantic search corpus |
| `market_states` | Historical market snapshots |
| `regime_history` | Regime classifications linked to market states |
| `agent_cycles` | Orchestrator audit trail |

### pgvector

```sql
CREATE EXTENSION IF NOT EXISTS vector;

ALTER TABLE research_memory ADD COLUMN embedding_vec vector(8);

CREATE INDEX idx_research_memory_embedding_hnsw
ON research_memory
USING hnsw (embedding_vec vector_cosine_ops);
```

Similarity search:

```sql
SELECT *, 1 - (embedding_vec <=> :query::vector) AS similarity
FROM research_memory
WHERE embedding_vec IS NOT NULL
ORDER BY embedding_vec <=> :query::vector
LIMIT 5;
```

When pgvector is unavailable (SQLite), `VectorMemoryStore` falls back to Python cosine similarity.

## Alembic Migrations

```bash
# Apply migrations
alembic upgrade head

# Create new migration after model changes
alembic revision --autogenerate -m "description"
```

Initial revision: `alembic/versions/001_initial_schema.py`

Runtime schema upgrades for pgvector are idempotent in `quantos/db/migrate.py`.

## Health Checks

`GET /health` returns:

```json
{
  "status": "healthy",
  "database": {
    "backend": "postgresql",
    "connected": true,
    "pgvector": true
  }
}
```

## Persistence Verification

Experiment results survive API restarts when using PostgreSQL:

```bash
# Run experiment
curl -X POST http://localhost:8000/api/v1/research/experiments/run \
  -d '{"strategy": "spy_200d_trend"}'

# Restart API, then list experiments
curl http://localhost:8000/api/v1/research/experiments
```
