import type {
  AgentStatusResponse,
  ExperimentSummary,
  MarketState,
  MorningBriefing,
  RegimeIntelligence,
  SystemStatus,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

async function fetchJSON<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text.slice(0, 200)}`);
  }
  return res.json();
}

export const api = {
  health: () => fetchJSON<{ status: string; database: Record<string, unknown> }>("/health"),
  systemStatus: () => fetchJSON<SystemStatus>("/system/status"),
  briefing: () => fetchJSON<MorningBriefing>("/api/v1/briefing"),
  marketState: () => fetchJSON<MarketState>("/api/v1/market/state"),
  marketRegime: () => fetchJSON<RegimeIntelligence>("/api/v1/market/regime"),
  experiments: (limit = 20) =>
    fetchJSON<ExperimentSummary[]>(`/api/v1/research/experiments?limit=${limit}`),
  agentStatus: () => fetchJSON<AgentStatusResponse>("/api/v1/agents/status"),
  riskLimits: () => fetchJSON<Record<string, unknown>>("/api/v1/risk/limits"),
  portfolio: () => fetchJSON<Record<string, unknown>>("/api/v1/portfolio/overview"),
  strategies: () => fetchJSON<Array<{ name: string; category: string; hypothesis: string }>>("/api/v1/strategies/"),
  runCycle: (market_data?: Record<string, unknown>) =>
    fetchJSON<Record<string, unknown>>("/api/v1/agents/cycle", {
      method: "POST",
      body: JSON.stringify({ market_data: market_data || {} }),
    }),
  runDiscovery: (hypotheses = 2) =>
    fetchJSON<unknown[]>("/api/v1/discovery/discover", {
      method: "POST",
      body: JSON.stringify({ hypotheses_per_cycle: hypotheses }),
    }),
};
