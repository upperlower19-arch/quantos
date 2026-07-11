"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export default function StrategiesPage() {
  const { data, isLoading } = useQuery({ queryKey: ["strategies"], queryFn: api.strategies });

  return (
    <div className="space-y-6 p-8">
      <header>
        <h1 className="text-2xl font-light">Strategy Factory</h1>
        <p className="text-sm text-[var(--text-secondary)]">Seed strategy genomes from QuantOS researchers</p>
      </header>
      {isLoading && <p className="text-[var(--text-muted)]">Loading...</p>}
      {data && (
        <div className="grid gap-3 lg:grid-cols-2">
          {data.map((s) => (
            <div key={s.name} className="rounded-lg border border-[var(--border)] p-4">
              <div className="flex justify-between">
                <span className="font-mono font-medium">{s.name}</span>
                <span className="text-xs uppercase text-[var(--text-muted)]">{s.category}</span>
              </div>
              <p className="mt-2 text-sm text-[var(--text-secondary)]">{s.hypothesis}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
