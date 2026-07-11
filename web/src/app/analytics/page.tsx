import { WorkspaceUnavailable } from "@/components/workspace-unavailable";

export default function AnalyticsPage() {
  return (
    <WorkspaceUnavailable
      workspace="Analytics"
      reason="Advanced analytics workspace requires historical performance data aggregation — coming in v0.5."
    />
  );
}
