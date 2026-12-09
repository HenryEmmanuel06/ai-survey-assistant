"use client";

import { useState } from "react";
import {
  AlertOctagon,
  Globe,
  MonitorPlay,
  Pause,
  Play,
  ShieldAlert,
  Square,
} from "lucide-react";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";
import { useBrowserState, useEmergencyStopSession, usePauseResearchSession, useResearchAccounts, useResearchSessions, useResumeResearchSession, useStartResearchSession, useStopResearchSession, useSyntheticProfiles } from "@/hooks/queries";
import { useSessionEvents } from "@/hooks/useSessionEvents";
import { formatCurrency, formatDate, formatDuration } from "@/lib/utils";
import type { ResearchSession } from "@/types/api";

function SessionMonitor({ session }: { session: ResearchSession }) {
  const { events, connected } = useSessionEvents(session.id);
  const { data: browser } = useBrowserState(session.id);
  const pause = usePauseResearchSession();
  const resume = useResumeResearchSession();
  const stop = useStopResearchSession();
  const kill = useEmergencyStopSession();

  const live = events.at(-1);
  const status = live?.status ?? session.status;
  const active = ["queued", "running", "paused"].includes(status);

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <div>
          <CardTitle className="text-base">
            Session {session.id.slice(0, 8)}{" "}
            <Badge variant="muted" className="ml-1">{session.mode.replace("_", " ")}</Badge>
          </CardTitle>
          <CardDescription>
            {connected ? "live" : "polling"} · started {formatDate(session.started_at ?? session.created_at)}
          </CardDescription>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={statusVariant(status)}>{status}</Badge>
          {status === "running" && (
            <Button size="sm" variant="outline" onClick={() => pause.mutate(session.id)}>
              <Pause className="h-3 w-3" /> Pause
            </Button>
          )}
          {status === "paused" && (
            <Button size="sm" variant="outline" onClick={() => resume.mutate(session.id)}>
              <Play className="h-3 w-3" /> Resume
            </Button>
          )}
          {active && (
            <>
              <Button size="sm" variant="destructive" onClick={() => stop.mutate(session.id)}>
                <Square className="h-3 w-3" /> Stop
              </Button>
              <Button size="sm" variant="destructive" onClick={() => kill.mutate(session.id)}>
                <AlertOctagon className="h-3 w-3" /> Emergency
              </Button>
            </>
          )}
        </div>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <div className="grid gap-2 sm:grid-cols-4">
          <div><p className="text-muted-foreground">Processed</p>
            <p className="font-medium">{session.questions_processed} questions</p></div>
          <div><p className="text-muted-foreground">Completed / Skipped / Failed</p>
            <p className="font-medium">
              {session.surveys_completed} / {session.surveys_skipped} / {session.surveys_failed}
            </p></div>
          <div><p className="text-muted-foreground">AI usage</p>
            <p className="font-medium">
              {session.ai_tokens_used.toLocaleString()} tokens · {formatCurrency(session.ai_cost_usd, "USD")}
            </p></div>
          <div><p className="text-muted-foreground">Interventions</p>
            <p className="font-medium">{session.human_interventions}</p></div>
        </div>

        {session.current_question && (
          <p><span className="text-muted-foreground">Current question:</span> {session.current_question}</p>
        )}
        {session.error_message && (
          <p className="text-destructive">{session.error_message}</p>
        )}

        {browser && (
          <div className="rounded-md border bg-muted/40 p-3">
            <p className="mb-1 flex items-center gap-1 text-xs font-medium text-muted-foreground">
              <MonitorPlay className="h-3 w-3" /> Browser monitor
            </p>
            <p className="flex items-center gap-1 truncate text-xs">
              <Globe className="h-3 w-3 shrink-0" /> {browser.current_url ?? "—"}
            </p>
            {browser.last_screenshot && (
              <p className="mt-1 text-xs text-muted-foreground">
                last screenshot: {browser.last_screenshot}
              </p>
            )}
            {browser.navigation_history.length > 0 && (
              <details className="mt-1 text-xs text-muted-foreground">
                <summary>Navigation history ({browser.navigation_history.length})</summary>
                <ul className="ml-4 mt-1 max-h-24 overflow-y-auto">
                  {browser.navigation_history.map((u, i) => <li key={i} className="truncate">{u}</li>)}
                </ul>
              </details>
            )}
          </div>
        )}

        <div className="max-h-32 space-y-0.5 overflow-y-auto text-xs text-muted-foreground">
          {events.slice(-12).reverse().map((e, i) => (
            <p key={i}>[{e.status}] {e.message ?? e.current_question ?? ""}</p>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

export default function AutomationCenterPage() {
  const { data: accounts } = useResearchAccounts();
  const { data: profiles } = useSyntheticProfiles();
  const { data: sessions } = useResearchSessions();
  const start = useStartResearchSession();
  const [accountId, setAccountId] = useState("");
  const [profileId, setProfileId] = useState("");
  const [mode, setMode] = useState<"manual_review" | "autonomous">("manual_review");
  const [error, setError] = useState<string | null>(null);

  const connectedAccounts = accounts?.filter((a) => a.status === "connected") ?? [];
  const active = sessions?.filter((s) => ["queued", "running", "paused"].includes(s.status)) ?? [];
  const finished = sessions?.filter((s) => !["queued", "running", "paused"].includes(s.status)) ?? [];

  const launch = () => {
    if (!accountId) return;
    setError(null);
    start.mutate(
      { account_id: accountId, synthetic_profile_id: profileId || undefined, mode },
      { onError: (e) => setError(e.message) }
    );
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Automation Center</h1>
      <p className="text-sm text-muted-foreground">
        Orchestrate authorized testing sessions. All automation stays inside
        approved origins; unknown survey requirements pause for admin review.
      </p>

      <Card>
        <CardHeader>
          <CardTitle>Start testing session</CardTitle>
          <CardDescription>Requires a connected research account</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-end gap-3">
          <div className="space-y-1">
            <Label>Research account</Label>
            <Select className="w-64" value={accountId} onChange={(e) => setAccountId(e.target.value)}>
              <option value="">Select connected account…</option>
              {connectedAccounts.map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}
            </Select>
          </div>
          <div className="space-y-1">
            <Label>Synthetic profile</Label>
            <Select className="w-56" value={profileId} onChange={(e) => setProfileId(e.target.value)}>
              <option value="">None</option>
              {profiles?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </Select>
          </div>
          <div className="space-y-1">
            <Label>Execution mode</Label>
            <Select className="w-48" value={mode}
              onChange={(e) => setMode(e.target.value as typeof mode)}>
              <option value="manual_review">Manual review</option>
              <option value="autonomous">Autonomous</option>
            </Select>
          </div>
          <Button onClick={launch} disabled={!accountId || start.isPending}>
            <Play className="h-4 w-4" /> {start.isPending ? "Starting…" : "Start session"}
          </Button>
          {!connectedAccounts.length && (
            <p className="text-sm text-amber-600">
              Connect a research account first (Research Accounts page).
            </p>
          )}
        </CardContent>
        {error && <p className="px-6 pb-4 text-sm text-destructive">{error}</p>}
        {start.isError && error && (
          <p className="px-6 pb-4 text-xs text-muted-foreground">
            If this reports "not configured", set RESEARCH_* and SESSION_ENCRYPTION_KEY
            in backend/.env (fail-closed by design).
          </p>
        )}
      </Card>

      <div className="space-y-4">
        <h2 className="text-lg font-semibold">Active sessions</h2>
        {!active.length && <p className="text-sm text-muted-foreground">No active sessions.</p>}
        {active.map((s) => <SessionMonitor key={s.id} session={s} />)}
      </div>

      {finished.length > 0 && (
        <div className="space-y-4">
          <h2 className="text-lg font-semibold">History</h2>
          {finished.slice(0, 8).map((s) => (
            <Card key={s.id}>
              <CardContent className="flex items-center justify-between py-3 text-sm">
                <span>
                  Session {s.id.slice(0, 8)} — {formatDate(s.started_at)}
                  {s.ended_at && s.started_at && (
                    <> · {formatDuration((new Date(s.ended_at).getTime() - new Date(s.started_at).getTime()) / 1000)}</>
                  )}
                </span>
                <span className="flex items-center gap-2">
                  {s.surveys_completed} done / {s.surveys_skipped} skipped / {s.surveys_failed} failed
                  <Badge variant={statusVariant(s.status)}>{s.status}</Badge>
                  {s.emergency_stop && <ShieldAlert className="h-4 w-4 text-destructive" />}
                </span>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
