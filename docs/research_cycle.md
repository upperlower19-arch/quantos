# Research Cycle

## Overview

QuantOS research follows an institutional hypothesis → evidence → memory loop.

```
Observe → Hypothesize → Experiment → Assess → Remember → Improve
```

## Phase 1: Observe

**Market Intelligence Agent** fetches live data and classifies regime.

```bash
GET /api/v1/market/state
GET /api/v1/market/regime
```

`MarketState` includes:

- **equities** — SPY, QQQ, IWM snapshots
- **volatility** — VIX, realized vol, IV term structure
- **rates** — Fed funds, 10Y/2Y, yield curve spread
- **inflation** — CPI YoY, unemployment (FRED when configured)
- **liquidity** — Dollar index, breadth, volume
- **sentiment** — Fear/greed proxy
- **regime** — Primary regime classification

Snapshots are stored in `market_states`; regime outputs in `regime_history`.

## Phase 2: Hypothesize

**Research Scientist Agent** generates hypotheses from regime context and research memory.

- LLM mode: OpenAI-compatible API when `QUANTOS_LLM_ENABLED=true`
- Rule-based fallback: Template selection by regime

Memory gate: skips hypotheses similar (>85% cosine) to past failures.

## Phase 3: Experiment

**ExperimentRunner** executes the validation pipeline:

1. In-sample backtest (70% of data)
2. Validation gates (Sharpe, drawdown, trade count)
3. Out-of-sample backtest (30% holdout)
4. Walk-forward analysis (4+ windows)
5. Monte Carlo survival test

Non-backtestable strategies (options events, etc.) are rejected with explicit reasons.

## Phase 4: Assess

**BayesianRanker** produces institutional edge assessment:

```json
{
  "observed_sharpe": 1.2,
  "deflated_sharpe": 0.82,
  "probability_backtest_overfitting": 0.18,
  "confidence": "high",
  "rejection_reasons": []
}
```

### Deflated Sharpe Ratio

Adjusts for:

- Number of trials (multiple testing)
- Strategy family correlation (momentum trials are correlated)
- Sample length and return distribution (skew/kurtosis)

### Rejection Reasons

Automatic flags when:

| Reason | Trigger |
|--------|---------|
| `insufficient_trades` | < 30 trades |
| `unstable_walk_forward` | Walk-forward pass rate < 50% |
| `high_regime_dependence` | Sharpe varies > 80% across regimes |
| `excessive_drawdown` | Max drawdown > 25% |
| `deflated_sharpe_below_threshold` | DSR ≤ 0 |
| `severe_oos_degradation` | OOS Sharpe < 30% of IS |
| `high_backtest_overfitting_risk` | PBO ≥ 50% |

## Phase 5: Remember

Successful and failed experiments become `ResearchMemory` entries with 8-dimensional embeddings.

**VectorMemoryStore** enables similarity search:

- PostgreSQL: `ORDER BY embedding_vec <=> query_vec`
- SQLite: Python cosine fallback

Past failures inform future hypothesis generation.

## Phase 6: Improve

**MutationEngine** generates variants of promising strategies.

**CRO Agent** produces monthly research summaries: discoveries, gaps, dead strategies.

## API Workflow

```bash
# 1. Check regime
curl http://localhost:8000/api/v1/market/regime

# 2. Run discovery
curl -X POST http://localhost:8000/api/v1/discovery/discover \
  -H "Content-Type: application/json" \
  -d '{"hypotheses": 3}'

# 3. Review experiments
curl http://localhost:8000/api/v1/research/experiments

# 4. Full cycle with risk gates
curl -X POST http://localhost:8000/api/v1/agents/cycle
```

## Acceptance Criteria (v0.4)

- Experiments persist across API restarts (PostgreSQL)
- Similar strategy search uses pgvector on PostgreSQL
- Regime engine compares current vs historical market states
- Bayesian assessment includes confidence and rejection reasons
