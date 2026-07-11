"use client";

import { useEffect, useState } from "react";
import { Search, Command } from "lucide-react";
import { api } from "@/lib/api";
import type { SystemStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

interface TopBarProps {
  onOpenCommand: () => void;
}

export function TopBar({ onOpenCommand }: TopBarProps) {
  const [status, setStatus] = useState<SystemStatus | null>(null);

  useEffect(() => {
    api.systemStatus().then(setStatus).catch(() => setStatus(null));
    const interval = setInterval(() => {
      api.systemStatus().then(setStatus).catch(() => {});
    }, 30000);
    return () => clearInterval(interval);
  }, []);

  const overall = status?.status || "unknown";
  const statusColor =
    overall === "healthy"
      ? "text-[var(--success)]"
      : overall === "degraded"
        ? "text-[var(--warning)]"
        : "text-[var(--error)]";

  return (
    <header className="flex h-12 items-center justify-between border-b border-[var(--border)] bg-[var(--bg-surface)] px-4">
      <button
        onClick={onOpenCommand}
        className="flex items-center gap-2 rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] px-3 py-1.5 text-sm text-[var(--text-secondary)] transition-colors hover:border-[var(--accent)]/40 hover:text-[var(--text-primary)]"
      >
        <Search className="h-3.5 w-3.5" />
        <span>Ask QuantOS anything...</span>
        <kbd className="ml-4 hidden rounded border border-[var(--border)] bg-[var(--bg-base)] px-1.5 py-0.5 text-[10px] font-mono sm:inline">
          ⌘K
        </kbd>
      </button>

      <div className="flex items-center gap-4 text-xs">
        <div className="hidden items-center gap-3 md:flex">
          {status &&
            Object.entries(status.components)
              .slice(0, 4)
              .map(([name, comp]) => (
                <span key={name} className="text-[var(--text-muted)]">
                  {name}:{" "}
                  <span
                    className={cn(
                      comp.status === "healthy" && "text-[var(--success)]",
                      comp.status === "degraded" && "text-[var(--warning)]",
                      comp.status === "unavailable" && "text-[var(--error)]",
                      comp.status === "not_configured" && "text-[var(--text-muted)]"
                    )}
                  >
                    {comp.status}
                  </span>
                </span>
              ))}
        </div>
        <div className={cn("flex items-center gap-1.5 font-medium", statusColor)}>
          <Command className="h-3 w-3" />
          {overall}
        </div>
      </div>
    </header>
  );
}
