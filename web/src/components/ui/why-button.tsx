"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";

interface WhyButtonProps {
  explanation: string;
  className?: string;
}

export function WhyButton({ explanation, className }: WhyButtonProps) {
  const [open, setOpen] = useState(false);

  if (!explanation) return null;

  return (
    <span className={cn("relative inline-block", className)}>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="ml-1 rounded px-1.5 py-0.5 text-[10px] uppercase tracking-wider text-[var(--accent)] hover:bg-[var(--accent)]/10"
        aria-expanded={open}
      >
        Why?
      </button>
      {open && (
        <div className="absolute left-0 top-full z-50 mt-1 w-72 rounded-md border border-[var(--border)] bg-[var(--bg-elevated)] p-3 text-xs leading-relaxed text-[var(--text-secondary)] shadow-xl">
          {explanation}
        </div>
      )}
    </span>
  );
}
