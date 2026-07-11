import { WorkspaceUnavailable } from "@/components/workspace-unavailable";

export default function OptionsPage() {
  return (
    <WorkspaceUnavailable
      workspace="Options Lab"
      reason="QUANTOS_OPTIONS_ENABLED=false. Real option chains and Greeks require a production options data provider."
    />
  );
}
