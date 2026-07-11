"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { formatNumber, formatPercent } from "@/lib/utils";

export default function MarketsPage() {
  const { data: regime, isLoading: regimeLoading } = useQuery({
    queryKey: ["regime"],
    queryFn: api.marketRegime,
    refetchInterval: 60_000,
  });
  const { data: state, isLoading: stateLoading } = useQuery({
    queryKey: ["market-state"],
    queryFn: api.marketState,
    refetchInterval: 60_000,
  });

  if (regimeLoading || stateLoading) {
    return <div className="p-8 text-[var(--text-muted)]">Loading market intelligence...</div>;
  }

  return (
    <div className="space-y-6 p-8">
      <header>
        <h1 className="text-2xl font-light">Market Intelligence</h1>
        <p className="text-sm text-[var(--text-secondary)]">Live data from QuantOS backend</p>
      </header>

      {regime && (
        <section className="rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-6">
          <div className="flex items-baseline justify-between">
            <div>
              <div className="text-xs uppercase tracking-widest text-[var(--text-muted)]">Primary Regime</div>
              <div className="mt-1 text-3xl font-light capitalize">{regime.regime.replace(/_/g, " ")}</div>
            </div>
            <div className="text-right">
              <div className="text-xs text-[var(--text-muted)]">Confidence</div>
              <div className="font-mono text-xl">{formatPercent(regime.confidence)}</div>
            </div>
          </div>
          <p className="mt-4 text-sm leading-relaxed text-[var(--text-secondary)]">{regime.narrative}</p>
          {regime.historical_analogs?.length > 0 && (
            <p className="mt-2 text-xs text-[var(--text-muted)]">
              Historical analogs: {regime.historical_analogs.join(" · ")}
            </p>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            {regime.recommended_strategies?.map((s) => (
              <span key={s} className="rounded-full border border-[var(--success)]/30 px-2.5 py-0.5 text-xs text-[var(--success)]">
                + {s}
              </span>
            ))}
            {regime.strategies_to_avoid?.map((s) => (
              <span key={s} className="rounded-full border border-[var(--error)]/30 px-2.5 py-0.5 text-xs text-[var(--error)]">
                − {s}
              </span>
            ))}
          </div>
        </section>
      )}

      {state && (
        <section>
          <div className="mb-3 text-xs uppercase tracking-widest text-[var(--text-muted)]">Equities</div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {Object.entries(state.equities).map(([sym, eq]) => (
              <div key={sym} className="rounded-lg border border-[var(--border)] p-4">
                <div className="flex justify-between">
                  <span className="font-mono font-medium">{sym}</span>
                  <span className="font-mono text-lg">${formatNumber(eq.price)}</span>
                </div>
                <div className="mt-2 grid grid-cols-2 gap-2 text-xs text-[var(--text-muted)]">
                  <span>20d: <span className={eq.change_20d >= 0 ? "text-[var(--success)]" : "text-[var(--error)]"}>{formatPercent(eq.change_20d)}</span></span>
                  <span>Vol: {formatPercent(eq.realized_vol_20d)}</span>
                  <span>200d MA: {formatPercent(eq.trend_200d)}</span>
                  <span>1d: {formatPercent(eq.change_1d)}</span>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {state?.breadth && (
        <section className="rounded-lg border border-[var(--border)] p-4">
          <div className="text-xs uppercase tracking-widest text-[var(--text-muted)]">Breadth</div>
          <div className="mt-2 flex gap-6 font-mono text-sm">
            {Object.entries(state.breadth).map(([k, v]) => (
              <span key={k}>{k}: {formatPercent(v as number)}</span>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
