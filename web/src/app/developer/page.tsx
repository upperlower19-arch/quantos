"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export default function DeveloperPage() {
  const { data: system } = useQuery({ queryKey: ["system"], queryFn: api.systemStatus, refetchInterval: 15_000 });
  const { data: health } = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 15_000 });
  const { data: agents } = useQuery({ queryKey: ["agents"], queryFn: api.agentStatus });

  return (
    <div className="space-y-6 p-8 font-mono text-sm">
      <header>
        <h1 className="font-sans text-2xl font-light">Developer Console</h1>
        <p className="font-sans text-sm text-[var(--text-secondary)]">Live infrastructure status — no placeholders</p>
      </header>

      <section className="rounded-lg border border-[var(--border)] p-4">
        <div className="text-xs uppercase text-[var(--text-muted)]">Health</div>
        <pre className="mt-2 overflow-x-auto text-xs">{JSON.stringify(health, null, 2)}</pre>
      </section>

      <section className="rounded-lg border border-[var(--border)] p-4">
        <div className="text-xs uppercase text-[var(--text-muted)]">System Status</div>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {system &&
            Object.entries(system.components).map(([name, comp]) => (
              <div key={name} className="flex justify-between rounded border border-[var(--border-subtle)] px-3 py-2">
                <span>{name}</span>
                <span
                  className={
                    comp.status === "healthy"
                      ? "text-[var(--success)]"
                      : comp.status === "degraded"
                        ? "text-[var(--warning)]"
                        : comp.status === "unavailable"
                          ? "text-[var(--error)]"
                          : "text-[var(--text-muted)]"
                  }
                >
                  {comp.status}
                </span>
              </div>
            ))}
        </div>
        {system?.config_errors && system.config_errors.length > 0 && (
          <pre className="mt-3 text-xs text-[var(--error)]">{JSON.stringify(system.config_errors, null, 2)}</pre>
        )}
      </section>

      <section className="rounded-lg border border-[var(--border)] p-4">
        <div className="text-xs uppercase text-[var(--text-muted)]">Agents</div>
        <pre className="mt-2 overflow-x-auto text-xs">{JSON.stringify(agents, null, 2)}</pre>
      </section>
    </div>
  );
}
