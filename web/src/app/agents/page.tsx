"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { WhyButton } from "@/components/ui/why-button";

const STATUS_COLORS: Record<string, string> = {
  active: "bg-[var(--success)]",
  idle: "bg-[var(--text-muted)]",
  alert: "bg-[var(--error)]",
};

export default function AgentsPage() {
  const { data: status, refetch } = useQuery({
    queryKey: ["agents"],
    queryFn: api.agentStatus,
    refetchInterval: 15_000,
  });

  const agents = status?.agents ?? [];

  return (
    <div className="space-y-6 p-8">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-light">AI Agents</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Your quantitative research team — live status from orchestrator
          </p>
        </div>
        <button
          onClick={() =>
            api.runCycle().then(() => {
              refetch();
            })
          }
          className="rounded-md border border-[var(--accent)] px-4 py-2 text-sm text-[var(--accent)] hover:bg-[var(--accent)]/10"
        >
          Run Cycle
        </button>
      </header>

      {status?.kill_switch === true && (
        <div className="rounded-lg border border-[var(--error)]/40 bg-[var(--error)]/10 p-4 text-sm text-[var(--error)]">
          Kill switch ACTIVE — Sentinel has halted execution
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {agents.map((agent) => (
          <div
            key={agent.id}
            className="rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-4"
          >
            <div className="flex items-center gap-2">
              <span className="text-lg">{agent.avatar}</span>
              <span
                className={cn(
                  "h-2 w-2 rounded-full animate-pulse-dot",
                  STATUS_COLORS[agent.status] || STATUS_COLORS.active
                )}
              />
              <span className="font-medium">{agent.name}</span>
            </div>
            <p className="mt-1 text-xs text-[var(--text-muted)]">{agent.role}</p>
            <p className="mt-2 text-xs text-[var(--text-secondary)]">{agent.current_task}</p>
            <div className="mt-3 h-1 overflow-hidden rounded-full bg-[var(--border)]">
              <div
                className="h-full rounded-full bg-[var(--accent)]"
                style={{ width: `${agent.confidence * 100}%` }}
              />
            </div>
            <p className="mt-2 text-[10px] italic text-[var(--text-muted)]">
              {agent.personality}
              <WhyButton explanation={agent.why} />
            </p>
          </div>
        ))}
      </div>

      <p className="text-xs text-[var(--text-muted)]">
        Agent network visualization (React Flow) — next iteration.{" "}
        <Link href="/assistant" className="text-[var(--accent)]">
          Ask the assistant about any agent →
        </Link>
      </p>
    </div>
  );
}
