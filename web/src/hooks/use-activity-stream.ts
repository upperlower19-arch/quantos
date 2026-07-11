"use client";

import { useEffect } from "react";
import { useAppStore } from "@/store/workspace";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export function useActivityStream() {
  const addActivity = useAppStore((s) => s.addActivity);
  const setFeed = useAppStore((s) => s.setActivityFeed);

  useEffect(() => {
    let es: EventSource | null = null;
    let cancelled = false;

    async function bootstrap() {
      try {
        const res = await fetch(`${API_BASE}/api/v1/activity/recent?limit=20`, { cache: "no-store" });
        if (res.ok && !cancelled) {
          const items = await res.json();
          setFeed(
            items.map((e: { id: string; message: string; timestamp: string; type: string; why?: string }) => ({
              id: e.id,
              message: e.message,
              time: e.timestamp,
              type: e.type,
              why: e.why,
            }))
          );
        }
      } catch {
        /* API may not be up yet */
      }

      es = new EventSource(`${API_BASE}/api/v1/activity/stream`);
      es.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.message) {
            addActivity(data.message, data.type, data.why);
          }
        } catch {
          /* ignore parse errors */
        }
      };
    }

    bootstrap();
    return () => {
      cancelled = true;
      es?.close();
    };
  }, [addActivity, setFeed]);
}
