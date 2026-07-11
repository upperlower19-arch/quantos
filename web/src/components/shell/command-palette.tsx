"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { Command } from "cmdk";
import { WORKSPACES } from "@/store/workspace";
import { api } from "@/lib/api";

interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function CommandPalette({ open, onOpenChange }: CommandPaletteProps) {
  const router = useRouter();
  const [experiments, setExperiments] = useState<Array<{ id: string; genome_name: string }>>([]);

  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        onOpenChange(!open);
      }
    };
    document.addEventListener("keydown", down);
    return () => document.removeEventListener("keydown", down);
  }, [open, onOpenChange]);

  useEffect(() => {
    if (open) {
      api.experiments(10).then(setExperiments).catch(() => setExperiments([]));
    }
  }, [open]);

  const run = useCallback(
    (fn: () => void) => {
      fn();
      onOpenChange(false);
    },
    [onOpenChange]
  );

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50">
      <div
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={() => onOpenChange(false)}
      />
      <div className="absolute left-1/2 top-[20%] w-full max-w-xl -translate-x-1/2 px-4">
        <Command
          className="overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-elevated)] shadow-2xl"
          label="Command Palette"
        >
          <Command.Input
            placeholder="Navigate, search, run agents..."
            className="w-full border-b border-[var(--border)] bg-transparent px-4 py-3 text-sm outline-none placeholder:text-[var(--text-muted)]"
          />
          <Command.List className="max-h-80 overflow-y-auto p-2">
            <Command.Empty className="px-3 py-6 text-center text-sm text-[var(--text-muted)]">
              No results.
            </Command.Empty>

            <Command.Group heading="Workspaces" className="text-xs text-[var(--text-muted)]">
              {WORKSPACES.map((ws) => (
                <Command.Item
                  key={ws.id}
                  value={ws.label}
                  onSelect={() => run(() => router.push(ws.href))}
                  className="cursor-pointer rounded-md px-3 py-2 text-sm text-[var(--text-primary)] aria-selected:bg-[var(--bg-hover)]"
                >
                  {ws.label}
                  <span className="ml-2 text-xs text-[var(--text-muted)]">{ws.description}</span>
                </Command.Item>
              ))}
            </Command.Group>

            <Command.Group heading="Actions" className="mt-2 text-xs text-[var(--text-muted)]">
              <Command.Item
                value="run agent cycle"
                onSelect={() =>
                  run(() => {
                    api.runCycle().catch(console.error);
                    router.push("/agents");
                  })
                }
                className="cursor-pointer rounded-md px-3 py-2 text-sm aria-selected:bg-[var(--bg-hover)]"
              >
                Run agent cycle
              </Command.Item>
              <Command.Item
                value="run discovery"
                onSelect={() =>
                  run(() => {
                    api.runDiscovery(2).catch(console.error);
                    router.push("/research");
                  })
                }
                className="cursor-pointer rounded-md px-3 py-2 text-sm aria-selected:bg-[var(--bg-hover)]"
              >
                Run autonomous discovery
              </Command.Item>
              <Command.Item
                value="system status"
                onSelect={() => run(() => router.push("/developer"))}
                className="cursor-pointer rounded-md px-3 py-2 text-sm aria-selected:bg-[var(--bg-hover)]"
              >
                Open developer console
              </Command.Item>
            </Command.Group>

            {experiments.length > 0 && (
              <Command.Group heading="Experiments" className="mt-2 text-xs text-[var(--text-muted)]">
                {experiments.map((e) => (
                  <Command.Item
                    key={e.id}
                    value={e.genome_name}
                    onSelect={() => run(() => router.push("/research"))}
                    className="cursor-pointer rounded-md px-3 py-2 text-sm aria-selected:bg-[var(--bg-hover)]"
                  >
                    {e.genome_name}
                  </Command.Item>
                ))}
              </Command.Group>
            )}
          </Command.List>
        </Command>
      </div>
    </div>
  );
}
