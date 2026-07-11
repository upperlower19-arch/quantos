"use client";

import { useState } from "react";
import Link from "next/link";
import { useStreamingChat } from "@/hooks/use-streaming-chat";
import { WhyButton } from "@/components/ui/why-button";

const SUGGESTIONS = [
  "Explain today's market regime",
  "What changed overnight?",
  "Show recent experiments",
  "What is portfolio risk?",
  "Why was the kill switch triggered?",
];

export default function AssistantPage() {
  const { messages, send, isStreaming, stop } = useStreamingChat();
  const [query, setQuery] = useState("");

  function handleSubmit(text: string) {
    if (!text.trim() || isStreaming) return;
    setQuery("");
    send(text.trim());
  }

  return (
    <div className="flex h-full flex-col p-8">
      <header className="mb-6">
        <h1 className="text-2xl font-light">AI Assistant</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Streaming responses with live evidence from QuantOS — never simulated
        </p>
      </header>

      <div className="mb-4 flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            onClick={() => handleSubmit(s)}
            disabled={isStreaming}
            className="rounded-full border border-[var(--border)] px-3 py-1 text-xs text-[var(--text-secondary)] hover:border-[var(--accent)]/40 hover:text-[var(--text-primary)] disabled:opacity-50"
          >
            {s}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSubmit(query);
        }}
        className="mb-4 flex gap-2"
      >
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask QuantOS anything..."
          disabled={isStreaming}
          className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-4 py-3 text-sm outline-none focus:border-[var(--accent)] disabled:opacity-50"
        />
        {isStreaming ? (
          <button
            type="button"
            onClick={stop}
            className="rounded-lg border border-[var(--error)]/50 px-4 py-2 text-sm text-[var(--error)]"
          >
            Stop
          </button>
        ) : (
          <button
            type="submit"
            className="rounded-lg bg-[var(--accent)] px-4 py-2 text-sm text-white hover:bg-[var(--accent-muted)]"
          >
            Ask
          </button>
        )}
      </form>

      <div className="flex-1 space-y-4 overflow-y-auto rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] p-6">
        {messages.length === 0 && (
          <p className="text-[var(--text-muted)]">
            Ask about market regime, research experiments, risk posture, or system health.
            Responses stream in real time with evidence cards.
          </p>
        )}
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={
              msg.role === "user"
                ? "ml-8 rounded-lg bg-[var(--bg-hover)] p-4 text-sm"
                : "mr-8 space-y-3"
            }
          >
            {msg.role === "user" ? (
              <p>{msg.content}</p>
            ) : (
              <>
                <div className="whitespace-pre-wrap text-sm leading-relaxed text-[var(--text-secondary)]">
                  {msg.content}
                  {msg.streaming && (
                    <span className="ml-1 inline-block h-4 w-1 animate-pulse bg-[var(--accent)]" />
                  )}
                </div>
                {msg.evidence && msg.evidence.length > 0 && !msg.streaming && (
                  <div className="grid gap-2 sm:grid-cols-2">
                    {msg.evidence.map((ev) => (
                      <div
                        key={ev.label}
                        className="rounded-md border border-[var(--border-subtle)] p-3 text-xs"
                      >
                        <div className="font-medium text-[var(--text-primary)]">{ev.label}</div>
                        <div className="mt-1 font-mono text-[var(--accent)]">{ev.value}</div>
                        <div className="mt-1 text-[var(--text-muted)]">
                          {ev.why}
                          <WhyButton explanation={ev.why} />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
                {msg.actions && msg.actions.length > 0 && !msg.streaming && (
                  <div className="flex flex-wrap gap-2">
                    {msg.actions.map((action) => (
                      <span
                        key={action}
                        className="rounded-full border border-[var(--border)] px-2 py-0.5 text-[10px] text-[var(--text-muted)]"
                      >
                        → {action}
                      </span>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>
        ))}
      </div>

      <p className="mt-3 text-xs text-[var(--text-muted)]">
        Powered by live QuantOS context
        {process.env.NEXT_PUBLIC_LLM_ENABLED === "true" ? " + Ollama streaming" : " (evidence mode)"}.
        Open <Link href="/" className="text-[var(--accent)]">Home</Link> for the briefing.
      </p>
    </div>
  );
}
