"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";
import { cn, formatNumber } from "@/lib/utils";
import { WhyButton } from "@/components/ui/why-button";
import { AgentCards } from "@/components/home/agent-cards";

const LABEL_MAP: Record<string, string> = {
  market_analyses: "Market analyses completed",
  hypotheses_tested: "Hypotheses tested",
  strategies_promoted: "Strategies promoted",
  strategies_retired: "Strategies retired",
  market_regime: "Market regime",
  portfolio_risk: "Portfolio risk",
};

const BRIEFING_SUBTITLE: Record<string, string> = {
  morning: "While you were away...",
  afternoon: "Here's what's happening today...",
  evening: "End of day summary...",
};

export function MorningBriefing() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["briefing"],
    queryFn: api.briefing,
    refetchInterval: 60_000,
  });

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center text-[var(--text-muted)]">
        <span className="animate-pulse-dot">Connecting to QuantOS...</span>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="rounded-lg border border-[var(--error)]/30 bg-[var(--error)]/5 p-6 text-sm text-[var(--error)]">
        Cannot load briefing — API unreachable. Start the backend with <code>make up</code> and set <code>API_URL</code> on Vercel.
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-8 p-8">
      <header>
        <h1 className="text-3xl font-light tracking-tight">{data.greeting}</h1>
        <p className="mt-1 text-[var(--text-secondary)]">
          {BRIEFING_SUBTITLE[data.briefing_type] || "While you were away..."}
        </p>
        {data.narrative && (
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
            {data.narrative}
          </p>
        )}
      </header>

      <section className="space-y-2">
        {data.overnight_summary.map((item) => (
          <div key={item.label} className="flex items-center gap-3 text-sm">
            <span
              className={cn(
                "text-base",
                item.status === "success" && "text-[var(--success)]",
                item.status === "warning" && "text-[var(--warning)]",
                item.status === "error" && "text-[var(--error)]",
                item.status === "info" && "text-[var(--text-muted)]"
              )}
            >
              {item.status === "success" || item.status === "info" ? "✓" : "!"}
            </span>
            <span className="text-[var(--text-primary)]">
              {LABEL_MAP[item.label] || item.label}:{" "}
              <strong className="font-mono">{String(item.value)}</strong>
              {item.explanation && <WhyButton explanation={item.explanation} />}
            </span>
          </div>
        ))}
      </section>

      {data.recommendation && (
        <section className="rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-6">
          <div className="text-xs uppercase tracking-widest text-[var(--text-muted)]">
            Today&apos;s Recommendation
          </div>
          <h2 className="mt-2 text-xl font-medium">{data.recommendation.title}</h2>
          <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
            {data.recommendation.rationale}
          </p>
          {data.recommendation.why && (
            <p className="mt-2 text-xs text-[var(--text-muted)]">
              <span className="text-[var(--accent)]">Why:</span> {data.recommendation.why}
            </p>
          )}
          {data.recommendation.action && (
            <Link
              href={data.recommendation.action}
              className="mt-4 inline-block text-sm text-[var(--accent)] hover:underline"
            >
              Review →
            </Link>
          )}
        </section>
      )}

      {data.agents && data.agents.length > 0 && <AgentCards agents={data.agents} />}

      {data.regime?.narrative && (
        <section className="rounded-lg border border-[var(--border)] p-5">
          <div className="flex items-center gap-2 text-xs uppercase tracking-widest text-[var(--text-muted)]">
            Market Regime
            <span className="font-mono normal-case text-[var(--accent)]">
              {data.regime.primary} · {Math.round((data.regime.confidence ?? 0) * 100)}%
            </span>
          </div>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">{data.regime.narrative}</p>
          {data.regime.analogs && data.regime.analogs.length > 0 && (
            <p className="mt-2 text-xs text-[var(--text-muted)]">
              Historical analogs: {data.regime.analogs.join(" · ")}
            </p>
          )}
        </section>
      )}

      {data.active_alerts.length > 0 && (
        <section className="rounded-lg border border-[var(--warning)]/30 bg-[var(--warning)]/5 p-4">
          <div className="text-xs font-medium uppercase text-[var(--warning)]">Active Alerts</div>
          <ul className="mt-2 space-y-1 text-sm text-[var(--text-secondary)]">
            {data.active_alerts.map((a) => (
              <li key={a}>• {a}</li>
            ))}
          </ul>
        </section>
      )}

      {data.recent_experiments.length > 0 && (
        <section>
          <div className="mb-3 text-xs uppercase tracking-widest text-[var(--text-muted)]">
            Recent Research
          </div>
          <div className="space-y-2">
            {data.recent_experiments.map((exp) => (
              <div
                key={exp.id}
                className="flex items-center justify-between rounded-md border border-[var(--border-subtle)] px-4 py-3 text-sm"
              >
                <div>
                  <span className="font-medium">{exp.genome_name}</span>
                  <span className="ml-2 text-[var(--text-muted)]">{exp.verdict || exp.status}</span>
                  {exp.why && <WhyButton explanation={exp.why} />}
                </div>
                <span className="font-mono text-[var(--text-secondary)]">
                  Sharpe {formatNumber(exp.sharpe)}
                </span>
              </div>
            ))}
          </div>
          <Link href="/research" className="mt-3 inline-block text-sm text-[var(--accent)]">
            View all experiments →
          </Link>
        </section>
      )}

      <div className="border-t border-[var(--border)] pt-6">
        <Link
          href="/assistant"
          className="block rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-4 py-3 text-sm text-[var(--text-muted)] transition-colors hover:border-[var(--accent)]/40"
        >
          Ask QuantOS anything...
        </Link>
      </div>
    </div>
  );
}
