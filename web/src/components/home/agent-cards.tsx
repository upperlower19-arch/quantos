"use client";

import Link from "next/link";
import type { AgentCard } from "@/lib/types";
import { cn } from "@/lib/utils";
import { WhyButton } from "@/components/ui/why-button";

const STATUS_COLORS: Record<string, string> = {
  active: "bg-[var(--success)]",
  idle: "bg-[var(--text-muted)]",
  alert: "bg-[var(--error)]",
};

export function AgentCards({ agents }: { agents: AgentCard[] }) {
  const featured = agents.slice(0, 6);

  return (
    <section>
      <div className="mb-3 flex items-center justify-between">
        <div className="text-xs uppercase tracking-widest text-[var(--text-muted)]">Research Team</div>
        <Link href="/agents" className="text-xs text-[var(--accent)] hover:underline">
          View all →
        </Link>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {featured.map((agent) => (
          <div
            key={agent.id}
            className="group rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-4 transition-colors hover:border-[var(--accent)]/30"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="text-xl">{agent.avatar}</span>
                <div>
                  <div className="font-medium">{agent.name}</div>
                  <div className="text-[11px] text-[var(--text-muted)]">{agent.role}</div>
                </div>
              </div>
              <span
                className={cn(
                  "mt-1 h-2 w-2 shrink-0 rounded-full animate-pulse-dot",
                  STATUS_COLORS[agent.status] || STATUS_COLORS.active
                )}
              />
            </div>
            <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">
              {agent.current_task}
            </p>
            <div className="mt-3">
              <div className="mb-1 flex justify-between text-[10px] text-[var(--text-muted)]">
                <span>Confidence</span>
                <span className="font-mono">{(agent.confidence * 100).toFixed(0)}%</span>
              </div>
              <div className="h-1 overflow-hidden rounded-full bg-[var(--border)]">
                <div
                  className="h-full rounded-full bg-[var(--accent)] transition-all duration-700"
                  style={{ width: `${agent.confidence * 100}%` }}
                />
              </div>
            </div>
            <div className="mt-2 text-[10px] italic text-[var(--text-muted)]">
              {agent.personality}
              <WhyButton explanation={agent.why} />
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
