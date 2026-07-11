import { WorkspaceUnavailable } from "@/components/workspace-unavailable";

export default function ExecutionPage() {
  return (
    <WorkspaceUnavailable
      workspace="Execution"
      reason="QUANTOS_EXECUTION_ENABLED=false. Real broker integration (Alpaca/IBKR) required — no simulated fills."
      backendStatus="broker: not_configured"
    />
  );
}
