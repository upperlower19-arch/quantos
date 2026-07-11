interface UnavailableProps {
  workspace: string;
  reason: string;
  backendStatus?: string;
}

export function WorkspaceUnavailable({ workspace, reason, backendStatus }: UnavailableProps) {
  return (
    <div className="flex h-full items-center justify-center p-8">
      <div className="max-w-md text-center">
        <div className="text-xs font-mono uppercase tracking-widest text-[var(--text-muted)]">
          NOT AVAILABLE
        </div>
        <h2 className="mt-3 text-xl font-medium">{workspace}</h2>
        <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">{reason}</p>
        {backendStatus && (
          <p className="mt-4 rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] p-3 font-mono text-xs text-[var(--text-muted)]">
            {backendStatus}
          </p>
        )}
        <p className="mt-6 text-xs text-[var(--text-muted)]">
          QuantOS does not show placeholder data. This workspace activates when the backend capability is ready.
        </p>
      </div>
    </div>
  );
}
