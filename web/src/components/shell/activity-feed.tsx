"use client";

import { useState } from "react";
import { useAppStore } from "@/store/workspace";
import { WhyButton } from "@/components/ui/why-button";
import { cn } from "@/lib/utils";

const TYPE_COLORS: Record<string, string> = {
  success: "text-[var(--success)]",
  error: "text-[var(--error)]",
  warning: "text-[var(--warning)]",
  agent: "text-[var(--accent)]",
  system: "text-[var(--text-secondary)]",
};

export function ActivityFeed() {
  const feed = useAppStore((s) => s.activityFeed);
  const [expanded, setExpanded] = useState(false);

  return (
    <footer
      className={cn(
        "border-t border-[var(--border)] bg-[var(--bg-surface)] transition-all",
        expanded ? "h-32" : "h-8"
      )}
    >
      <div className="flex h-8 items-center gap-4 px-4 text-[11px] text-[var(--text-muted)]">
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          className="flex shrink-0 items-center gap-1.5 font-medium uppercase tracking-wider hover:text-[var(--text-primary)]"
        >
          <span className="h-1.5 w-1.5 rounded-full bg-[var(--success)] animate-pulse-dot" />
          Live Activity
        </button>
        <div className="flex flex-1 gap-6 overflow-x-auto whitespace-nowrap">
          {feed.length === 0 ? (
            <span>Connecting to activity stream...</span>
          ) : (
            feed.slice(0, expanded ? 20 : 5).map((item) => (
              <span key={item.id} className={cn("text-[var(--text-secondary)]", TYPE_COLORS[item.type])}>
                {item.message}
                {item.why && <WhyButton explanation={item.why} />}
              </span>
            ))
          )}
        </div>
      </div>
      {expanded && feed.length > 0 && (
        <div className="h-24 overflow-y-auto border-t border-[var(--border-subtle)] px-4 py-2">
          {feed.map((item) => (
            <div key={item.id} className="flex gap-3 py-1 text-[11px]">
              <span className="shrink-0 font-mono text-[var(--text-muted)]">
                {new Date(item.time).toLocaleTimeString()}
              </span>
              <span className={TYPE_COLORS[item.type]}>{item.message}</span>
              {item.why && <span className="text-[var(--text-muted)]">— {item.why}</span>}
            </div>
          ))}
        </div>
      )}
    </footer>
  );
}
