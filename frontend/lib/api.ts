import { createClient } from "@/lib/supabase/client";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

async function authHeaders(): Promise<Record<string, string>> {
  const supabase = createClient();
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(await authHeaders()),
    ...((init?.headers as Record<string, string>) ?? {}),
  };
  const res = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = body?.error;
    throw new ApiError(res.status, err?.code ?? "http_error", err?.message ?? res.statusText);
  }
  return body as T;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: JSON.stringify(body ?? {}) }),
  patch: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "PATCH", body: JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "PUT", body: JSON.stringify(body) }),
  delete: (path: string) => request<void>(path, { method: "DELETE" }),
};

/** SSE stream for live job events. Caller must close the returned EventSource. */
export async function jobEventSource(jobId: string): Promise<EventSource> {
  const headers = await authHeaders();
  const token = headers.Authorization?.replace("Bearer ", "") ?? "";
  // EventSource cannot set headers; pass token as query param for the SSE endpoint.
  return new EventSource(`${API_URL}/automation/jobs/${jobId}/events?token=${encodeURIComponent(token)}`);
}

/** SSE stream for live research session events. */
export async function sessionEventSource(sessionId: string): Promise<EventSource> {
  const headers = await authHeaders();
  const token = headers.Authorization?.replace("Bearer ", "") ?? "";
  return new EventSource(`${API_URL}/research/sessions/${sessionId}/events?token=${encodeURIComponent(token)}`);
}
