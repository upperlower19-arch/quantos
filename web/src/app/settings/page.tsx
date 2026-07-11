export default function SettingsPage() {
  return (
    <div className="p-8">
      <h1 className="text-2xl font-light">Settings</h1>
      <p className="mt-2 text-sm text-[var(--text-secondary)]">
        Configuration is managed via <code className="font-mono text-xs">.env</code> at the project root.
        Restart the API after changes.
      </p>
      <ul className="mt-6 space-y-2 text-sm text-[var(--text-muted)]">
        <li>• QUANTOS_DATABASE_URL — PostgreSQL connection</li>
        <li>• QUANTOS_LLM_PROVIDER — ollama / openai</li>
        <li>• QUANTOS_MARKET_DATA_PROVIDER — polygon / yfinance</li>
        <li>• QUANTOS_EXECUTION_ENABLED — broker execution</li>
      </ul>
    </div>
  );
}
