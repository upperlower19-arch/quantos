"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export default function RiskPage() {
  const { data: limits } = useQuery({ queryKey: ["risk"], queryFn: api.riskLimits });
  const { data: agents } = useQuery({ queryKey: ["agents"], queryFn: api.agentStatus });

  const killSwitch = (agents as { kill_switch?: boolean })?.kill_switch;

  return (
    <div className="space-y-6 p-8">
      <header>
        <h1 className="text-2xl font-light">Risk Center</h1>
        <p className="text-sm text-[var(--text-secondary)]">Survival-first — highest authority</p>
      </header>

      {killSwitch && (
        <div className="rounded-lg border border-[var(--error)] bg-[var(--error)]/10 p-4 text-[var(--error)]">
          KILL SWITCH ACTIVE — All execution halted
        </div>
      )}

      {limits && (
        <section className="rounded-lg border border-[var(--border)] p-6">
          <div className="text-xs uppercase tracking-widest text-[var(--text-muted)]">Risk Limits</div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {Object.entries(limits).map(([k, v]) => (
              <div key={k} className="flex justify-between border-b border-[var(--border-subtle)] py-2 text-sm">
                <span className="text-[var(--text-secondary)]">{k}</span>
                <span className="font-mono">{String(v)}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      <p className="text-xs text-[var(--text-muted)]">
        VaR, stress tests, and scenario analysis — NOT AVAILABLE until backend implements them.
      </p>
    </div>
  );
}
