import { create } from "zustand";

export type WorkspaceId =
  | "home"
  | "assistant"
  | "markets"
  | "research"
  | "strategies"
  | "portfolio"
  | "risk"
  | "execution"
  | "options"
  | "analytics"
  | "memory"
  | "agents"
  | "developer"
  | "settings";

export interface Workspace {
  id: WorkspaceId;
  label: string;
  href: string;
  description: string;
}

export const WORKSPACES: Workspace[] = [
  { id: "home", label: "Home", href: "/", description: "Morning briefing & recommendations" },
  { id: "assistant", label: "AI Assistant", href: "/assistant", description: "Natural language command center" },
  { id: "markets", label: "Markets", href: "/markets", description: "Market intelligence & regime" },
  { id: "research", label: "Research Lab", href: "/research", description: "Experiments & evidence" },
  { id: "strategies", label: "Strategy Factory", href: "/strategies", description: "Strategy lifecycle" },
  { id: "portfolio", label: "Portfolio", href: "/portfolio", description: "Allocation & exposure" },
  { id: "risk", label: "Risk Center", href: "/risk", description: "Survival-first risk control" },
  { id: "execution", label: "Execution", href: "/execution", description: "Order lifecycle" },
  { id: "options", label: "Options Lab", href: "/options", description: "Options research" },
  { id: "analytics", label: "Analytics", href: "/analytics", description: "Performance analytics" },
  { id: "memory", label: "Research Memory", href: "/memory", description: "Institutional memory" },
  { id: "agents", label: "Agents", href: "/agents", description: "AI research team" },
  { id: "developer", label: "Developer Console", href: "/developer", description: "System infrastructure" },
  { id: "settings", label: "Settings", href: "/settings", description: "Configuration" },
];

interface AppState {
  inspectorOpen: boolean;
  inspectorContent: string | null;
  activityFeed: Array<{ id: string; message: string; time: string; type: string; why?: string }>;
  setInspector: (content: string | null) => void;
  toggleInspector: () => void;
  addActivity: (message: string, type?: string, why?: string) => void;
  setActivityFeed: (feed: AppState["activityFeed"]) => void;
}

export const useAppStore = create<AppState>((set) => ({
  inspectorOpen: false,
  inspectorContent: null,
  activityFeed: [],
  setInspector: (content) => set({ inspectorContent: content, inspectorOpen: !!content }),
  toggleInspector: () => set((s) => ({ inspectorOpen: !s.inspectorOpen })),
  addActivity: (message, type = "info", why) =>
    set((s) => ({
      activityFeed: [
        { id: crypto.randomUUID(), message, time: new Date().toISOString(), type, why },
        ...s.activityFeed.slice(0, 49),
      ],
    })),
  setActivityFeed: (feed) => set({ activityFeed: feed }),
}));
