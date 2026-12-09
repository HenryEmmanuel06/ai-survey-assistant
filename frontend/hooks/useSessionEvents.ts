"use client";

import { useEffect, useRef, useState } from "react";
import { sessionEventSource } from "@/lib/api";
import type { ResearchSession, SessionEvent } from "@/types/api";

interface SessionEventsState {
  snapshot: ResearchSession | null;
  events: SessionEvent[];
  connected: boolean;
}

/** Subscribe to a research session's SSE event stream with reconnect backoff. */
export function useSessionEvents(sessionId: string | undefined): SessionEventsState {
  const [state, setState] = useState<SessionEventsState>({
    snapshot: null, events: [], connected: false,
  });
  const retries = useRef(0);

  useEffect(() => {
    if (!sessionId) return;
    let es: EventSource | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let closed = false;

    const connect = async () => {
      if (closed) return;
      es = await sessionEventSource(sessionId);
      es.onopen = () => {
        retries.current = 0;
        setState((s: SessionEventsState) => ({ ...s, connected: true }));
      };
      es.addEventListener("snapshot", (e) => {
        setState((s) => ({ ...s, snapshot: JSON.parse(e.data) }));
      });
      es.addEventListener("update", (e) => {
        const event: SessionEvent = JSON.parse(e.data);
        setState((s) => ({ ...s, events: [...s.events.slice(-99), event] }));
      });
      es.onerror = () => {
        setState((s) => ({ ...s, connected: false }));
        es?.close();
        if (!closed) {
          const delay = Math.min(1000 * 2 ** retries.current++, 15000);
          timer = setTimeout(connect, delay);
        }
      };
    };

    void connect();
    return () => {
      closed = true;
      es?.close();
      if (timer) clearTimeout(timer);
    };
  }, [sessionId]);

  return state;
}
