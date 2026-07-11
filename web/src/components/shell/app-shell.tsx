"use client";

import { useState } from "react";
import { Sidebar } from "./sidebar";
import { TopBar } from "./top-bar";
import { CommandPalette } from "./command-palette";
import { ActivityFeed } from "./activity-feed";
import { Providers } from "./providers";
import { useActivityStream } from "@/hooks/use-activity-stream";

function ActivityStreamConnector() {
  useActivityStream();
  return null;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [commandOpen, setCommandOpen] = useState(false);

  return (
    <Providers>
      <ActivityStreamConnector />
      <div className="flex h-screen overflow-hidden bg-[var(--bg-base)] quantos-grid">
        <Sidebar />
        <div className="flex flex-1 flex-col overflow-hidden">
          <TopBar onOpenCommand={() => setCommandOpen(true)} />
          <main className="flex-1 overflow-y-auto">{children}</main>
          <ActivityFeed />
        </div>
        <CommandPalette open={commandOpen} onOpenChange={setCommandOpen} />
      </div>
    </Providers>
  );
}
