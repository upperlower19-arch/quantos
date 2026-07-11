import { WorkspaceUnavailable } from "@/components/workspace-unavailable";

export default function MemoryPage() {
  return (
    <WorkspaceUnavailable
      workspace="Research Memory"
      reason="Semantic memory search UI is wired to pgvector backend — use GET /api/v1/discovery/memory/similar for now."
      backendStatus="memory: healthy (pgvector)"
    />
  );
}
