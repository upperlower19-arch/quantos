"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Bot,
  Brain,
  Code2,
  Factory,
  FlaskConical,
  Home,
  LineChart,
  MessageSquare,
  PieChart,
  Settings,
  Shield,
  Sparkles,
  TrendingUp,
  Zap,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { WORKSPACES } from "@/store/workspace";

const ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  home: Home,
  assistant: MessageSquare,
  markets: TrendingUp,
  research: FlaskConical,
  strategies: Factory,
  portfolio: PieChart,
  risk: Shield,
  execution: Zap,
  options: LineChart,
  analytics: Activity,
  memory: Brain,
  agents: Bot,
  developer: Code2,
  settings: Settings,
};

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="flex h-full w-56 flex-col border-r border-[var(--border)] bg-[var(--bg-surface)]">
      <div className="flex items-center gap-2 border-b border-[var(--border)] px-4 py-4">
        <div className="flex h-8 w-8 items-center justify-center rounded-md bg-[var(--accent)]/20">
          <Sparkles className="h-4 w-4 text-[var(--accent)]" />
        </div>
        <div>
          <div className="text-sm font-semibold tracking-tight">QuantOS</div>
          <div className="text-[10px] uppercase tracking-widest text-[var(--text-muted)]">
            Research OS
          </div>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto px-2 py-3">
        {WORKSPACES.map((ws) => {
          const Icon = ICONS[ws.id] || Home;
          const active = pathname === ws.href || (ws.href !== "/" && pathname.startsWith(ws.href));
          return (
            <Link
              key={ws.id}
              href={ws.href}
              className={cn(
                "mb-0.5 flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors",
                active
                  ? "bg-[var(--bg-hover)] text-[var(--text-primary)]"
                  : "text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
              )}
            >
              <Icon className="h-4 w-4 shrink-0 opacity-70" />
              <span className="truncate">{ws.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-[var(--border)] p-3">
        <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
          <span className="h-1.5 w-1.5 rounded-full bg-[var(--success)] animate-pulse-dot" />
          System operational
        </div>
      </div>
    </aside>
  );
}
