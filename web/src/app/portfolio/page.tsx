"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export default function PortfolioPage() {
  const { data, isLoading } = useQuery({ queryKey: ["portfolio"], queryFn: api.portfolio });

  return (
    <div className="p-8">
      <h1 className="text-2xl font-light">Portfolio</h1>
      <p className="mt-1 text-sm text-[var(--text-secondary)]">Live portfolio state from backend</p>
      {isLoading && <p className="mt-6 text-[var(--text-muted)]">Loading...</p>}
      {data && (
        <pre className="mt-6 overflow-x-auto rounded-lg border border-[var(--border)] p-4 font-mono text-xs">
          {JSON.stringify(data, null, 2)}
        </pre>
      )}
    </div>
  );
}
