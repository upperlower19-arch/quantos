# API Reference

Base URL: `http://localhost:8000`

## Health

### `GET /health`

System health with database status.

**Response:**
```json
{
  "status": "healthy",
  "version": "0.4.0",
  "database": {
    "backend": "postgresql",
    "connected": true,
    "pgvector": true
  }
}
```

### `GET /ready`

Readiness probe. Returns `not_ready` in production if database is unavailable.

---

## Market

### `GET /api/v1/market/state`

Complete market snapshot: equities, volatility, rates, inflation, liquidity, sentiment, regime.

### `GET /api/v1/market/regime`

Regime intelligence with historical analogs, recommended strategies, and strategies to avoid.

### `GET /api/v1/market/equities/{symbol}`

Single equity snapshot (SPY, QQQ, IWM, etc.).

---

## Research

### `POST /api/v1/research/experiments/run`

Run a backtest experiment for a named strategy template.

**Body:**
```json
{"strategy": "spy_200d_trend"}
```

### `GET /api/v1/research/experiments`

List recent experiments with verdicts and metrics.

---

## Discovery

### `POST /api/v1/discovery/discover`

Autonomous alpha discovery — generates hypotheses, runs experiments, stores memory.

**Body:**
```json
{"hypotheses": 2}
```

### `GET /api/v1/discovery/reports`

Recent research scientist reports.

---

## Agents

### `POST /api/v1/agents/cycle`

Run full 10-phase orchestration cycle.

**Body (optional overrides):**
```json
{
  "market_data": {
    "vix": 18.0,
    "spy_momentum_20d": 0.05
  },
  "hypotheses_per_cycle": 2
}
```

### `GET /api/v1/agents/status`

Agent status and kill switch state.

---

## Risk

### `GET /api/v1/risk/limits`

Current risk limit configuration.

### `POST /api/v1/risk/kill-switch/activate`

Emergency portfolio halt.

### `POST /api/v1/risk/kill-switch/deactivate`

Resume after manual review.

---

## Strategies

### `GET /api/v1/strategies/`

List seed strategy hypotheses and templates.

### `GET /api/v1/portfolio/overview`

Portfolio overview (paper mode).

---

## Error Responses

| Status | Meaning |
|--------|---------|
| 503 | Database unavailable in production mode |
| 422 | Invalid request body |
| 404 | Resource not found |

## OpenAPI

Interactive docs: `http://localhost:8000/docs`
