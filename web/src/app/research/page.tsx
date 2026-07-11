"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { formatNumber, formatPercent } from "@/lib/utils";

export default function ResearchPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["experiments"],
    queryFn: () => api.experiments(30),
    refetchInterval: 30_000,
  });

  return (
    <div className="space-y-6 p-8">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-light">Research Lab</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Permanent experiment objects — persisted in PostgreSQL
          </p>
        </div>
        <button
          onClick={() => api.runDiscovery(2).then(() => window.location.reload())}
          className="rounded-md bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white hover:bg-[var(--accent-muted)]"
        >
          Run Discovery
        </button>
      </header>

      {isLoading && <p className="text-[var(--text-muted)]">Loading experiments...</p>}
      {error && (
        <p className="text-[var(--error)]">Failed to load experiments — is the API running?</p>
      )}

      {data && data.length === 0 && (
        <div className="rounded-lg border border-[var(--border)] p-8 text-center text-[var(--text-muted)]">
          No experiments yet. Run discovery or POST /api/v1/research/experiments/run
        </div>
      )}

      {data && data.length > 0 && (
        <div className="space-y-3">
          {data.map((exp) => (
            <article
              key={exp.id}
              className="rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-5"
            >
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h3 className="font-medium">{exp.genome_name}</h3>
                  <p className="mt-1 text-sm text-[var(--text-secondary)]">{exp.hypothesis}</p>
                </div>
                <div className="shrink-0 text-right">
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs ${
                      exp.verdict === "accepted"
                        ? "bg-[var(--success)]/10 text-[var(--success)]"
                        : exp.verdict === "rejected"
                          ? "bg-[var(--error)]/10 text-[var(--error)]"
                          : "bg-[var(--text-muted)]/10 text-[var(--text-muted)]"
                    }`}
                  >
                    {exp.verdict || exp.status}
                  </span>
                </div>
              </div>
              <div className="mt-3 flex gap-6 font-mono text-xs text-[var(--text-muted)]">
                <span>Sharpe {formatNumber(exp.sharpe_ratio)}</span>
                <span>Max DD {formatPercent(exp.max_drawdown)}</span>
                <span className="truncate">{exp.lesson}</span>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
