export type CapabilityStatus = "healthy" | "degraded" | "unavailable" | "not_configured";

export interface SystemComponent {
  status: CapabilityStatus;
  message: string;
}

export interface SystemStatus {
  status: string;
  environment: string;
  components: Record<string, SystemComponent>;
  flags: Record<string, boolean>;
  config_errors: string[];
}

export interface BriefingItem {
  label: string;
  value: string | number;
  status: "info" | "success" | "warning" | "error";
  explanation?: string;
}

export interface AgentCard {
  id: string;
  name: string;
  role: string;
  personality: string;
  avatar: string;
  department: string;
  status: string;
  progress: number;
  current_task: string;
  confidence: number;
  why: string;
}

export interface AgentStatusResponse {
  agents: AgentCard[];
  kill_switch: boolean;
  execution_mode: string;
  regime: string | null;
}

export interface EvidenceItem {
  label: string;
  value: string;
  why: string;
}

export interface MorningBriefing {
  greeting: string;
  briefing_type: "morning" | "afternoon" | "evening";
  generated_at: string;
  narrative?: string;
  overnight_summary: BriefingItem[];
  recommendation: {
    title: string;
    rationale: string;
    action: string | null;
    why?: string;
  } | null;
  regime: {
    primary?: string;
    confidence?: number;
    narrative?: string;
    recommended_strategies?: string[];
    strategies_to_avoid?: string[];
    analogs?: string[];
    error?: string;
  };
  portfolio_health: Record<string, unknown>;
  system_status: SystemStatus;
  recent_experiments: Array<{
    id: string;
    genome_name: string;
    verdict: string;
    status: string;
    sharpe: number | null;
    hypothesis: string;
    why?: string;
  }>;
  agents: AgentCard[];
  active_alerts: string[];
}

export interface ExperimentSummary {
  id: string;
  genome_name: string;
  hypothesis: string;
  status: string;
  verdict: string;
  lesson: string;
  sharpe_ratio: number | null;
  max_drawdown: number | null;
  report: string;
}

export interface RegimeIntelligence {
  regime: string;
  confidence: number;
  narrative: string;
  active_regimes: string[];
  historical_analogs: string[];
  recommended_strategies: string[];
  strategies_to_avoid: string[];
  market_summary: Record<string, unknown>;
}

export interface MarketState {
  equities: Record<string, {
    symbol: string;
    price: number;
    change_1d: number;
    change_20d: number;
    realized_vol_20d: number;
    trend_200d: number;
  }>;
  volatility: { vix: number; regime: string };
  macro: Record<string, unknown>;
  sentiment: { fear_greed_proxy: number };
  breadth: Record<string, number>;
}
