"use client";

import { useEffect, useRef, useState } from "react";
import { jobEventSource } from "@/lib/api";
import type { AutomationJob, JobEvent } from "@/types/api";

interface JobEventsState {
  snapshot: AutomationJob | null;
  events: JobEvent[];
  connected: boolean;
}

/** Subscribe to live job updates via SSE with automatic reconnect. */
export function useJobEvents(jobId: string | null) {
  const [state, setState] = useState<JobEventsState>({ snapshot: null, events: [], connected: false });
  const esRef = useRef<EventSource | null>(null);
  const retries = useRef(0);

  useEffect(() => {
    if (!jobId) return;
    let cancelled = false;
    let retryTimer: ReturnType<typeof setTimeout>;

    const connect = async () => {
      const es = await jobEventSource(jobId);
      esRef.current = es;

      es.onopen = () => {
        retries.current = 0;
        setState((s) => ({ ...s, connected: true }));
      };
      es.addEventListener("snapshot", (e) => {
        setState((s) => ({ ...s, snapshot: JSON.parse(e.data) }));
      });
      es.addEventListener("update", (e) => {
        const ev: JobEvent = JSON.parse(e.data);
        setState((s) => ({ ...s, events: [...s.events.slice(-199), ev] }));
        if (["completed", "failed", "cancelled"].includes(ev.status)) {
          es.close();
        }
      });
      es.onerror = () => {
        setState((s) => ({ ...s, connected: false }));
        es.close();
        if (!cancelled && retries.current < 8) {
          retryTimer = setTimeout(connect, Math.min(1000 * 2 ** retries.current++, 15_000));
        }
      };
    };

    void connect();
    return () => {
      cancelled = true;
      clearTimeout(retryTimer);
      esRef.current?.close();
    };
  }, [jobId]);

  return state;
}
