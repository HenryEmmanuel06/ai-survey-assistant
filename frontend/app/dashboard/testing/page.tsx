"use client";

import { useState } from "react";
import { Pause, Play, Plus, Square, Wand2 } from "lucide-react";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";
import {
  useCancelJob,
  useCreateJob,
  useCreateTemplateSurvey,
  useJobs,
  usePauseJob,
  useResumeJob,
  useSurveys,
  useTestProfiles,
} from "@/hooks/queries";
import { useJobEvents } from "@/hooks/useJobEvents";
import { formatDuration } from "@/lib/utils";
import type { AutomationJob } from "@/types/api";

function JobMonitor({ job }: { job: AutomationJob }) {
  const { snapshot, events, connected } = useJobEvents(job.id);
  const pause = usePauseJob();
  const resume = useResumeJob();
  const cancel = useCancelJob();

  const latest = events.at(-1);
  const progress = latest?.progress_percent ?? snapshot?.progress_percent ?? job.progress_percent;
  const currentQ = latest?.current_question ?? null;
  const status = latest?.status ?? job.status;
  const report = job.report ?? latest?.report;

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <div>
          <CardTitle className="text-base">Job {job.id.slice(0, 8)}</CardTitle>
          <CardDescription>
            {connected ? "Live" : "Disconnected"} · {events.length} events
          </CardDescription>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={statusVariant(status)}>{status}</Badge>
          {status === "running" && (
            <Button size="sm" variant="outline" onClick={() => pause.mutate(job.id)}>
              <Pause className="h-3 w-3" /> Pause
            </Button>
          )}
          {status === "paused" && (
            <Button size="sm" variant="outline" onClick={() => resume.mutate(job.id)}>
              <Play className="h-3 w-3" /> Resume
            </Button>
          )}
          {["queued", "running", "paused"].includes(status) && (
            <Button size="sm" variant="destructive" onClick={() => cancel.mutate(job.id)}>
              <Square className="h-3 w-3" /> Cancel
            </Button>
          )}
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        <div>
          <div className="h-2 w-full rounded bg-muted">
            <div className="h-2 rounded bg-primary transition-all" style={{ width: `${progress}%` }} />
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            {latest?.current_question_index ?? job.current_question_index}/
            {latest?.total_questions ?? job.total_questions} questions · {Math.round(progress)}%
          </p>
        </div>
        {currentQ && <p className="text-sm">Current: {currentQ}</p>}
        {(latest?.error_message ?? job.error_message) && (
          <p className="text-sm text-destructive">{latest?.error_message ?? job.error_message}</p>
        )}
        {report && (
          <div className="rounded-lg border bg-muted/40 p-3 text-sm">
            <p className="font-medium">Test report — {report.status}</p>
            <p className="text-muted-foreground">
              {report.questions_processed} processed · {report.successful_interactions} ok ·{" "}
              {report.failed_interactions} failed · {formatDuration(report.duration_seconds)} ·{" "}
              {report.screenshots.length} screenshots
            </p>
            {report.validation_errors.length > 0 && (
              <ul className="mt-1 text-destructive">
                {report.validation_errors.map((e, i) => <li key={i}>· {e.message}</li>)}
              </ul>
            )}
          </div>
        )}
        <div className="max-h-36 space-y-1 overflow-y-auto text-xs text-muted-foreground">
          {events.slice(-15).reverse().map((e, i) => (
            <p key={i}>[{e.status}] {e.message ?? e.current_question ?? ""}</p>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

export default function TestingPage() {
  const { data: surveys } = useSurveys();
  const { data: jobs } = useJobs();
  const { data: profiles } = useTestProfiles();
  const createJob = useCreateJob();
  const createTemplate = useCreateTemplateSurvey();
  const [surveyId, setSurveyId] = useState("");
  const [profileId, setProfileId] = useState("");
  const [useAi, setUseAi] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const launch = () => {
    if (!surveyId) return;
    setError(null);
    createJob.mutate(
      { mock_survey_id: surveyId, test_profile_id: profileId || undefined, use_ai_answers: useAi },
      { onError: (e) => setError(e.message) }
    );
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Survey Testing</h1>
      <p className="text-sm text-muted-foreground">
        Run automated tests against your mock survey environments. The automation
        engine only operates on explicitly allowed domains.
      </p>

      <Card>
        <CardHeader>
          <CardTitle>Launch test run</CardTitle>
          <CardDescription>Choose a mock survey and optional synthetic persona</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-end gap-3">
          <div className="space-y-1">
            <Label>Mock survey</Label>
            <Select className="w-64" value={surveyId} onChange={(e) => setSurveyId(e.target.value)}>
              <option value="">Select survey…</option>
              {surveys?.map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}
            </Select>
          </div>
          <div className="space-y-1">
            <Label>Test profile (optional)</Label>
            <Select className="w-52" value={profileId} onChange={(e) => setProfileId(e.target.value)}>
              <option value="">None</option>
              {profiles?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </Select>
          </div>
          <div className="space-y-1">
            <Label>Answers</Label>
            <Select className="w-44" value={useAi ? "ai" : "heuristic"}
              onChange={(e) => setUseAi(e.target.value === "ai")}>
              <option value="ai">AI-generated</option>
              <option value="heuristic">Heuristic (no AI)</option>
            </Select>
          </div>
          <Button onClick={launch} disabled={!surveyId || createJob.isPending}>
            <Play className="h-4 w-4" /> {createJob.isPending ? "Launching…" : "Run test"}
          </Button>
          {!surveys?.length && (
            <Button variant="outline" onClick={() => createTemplate.mutate()}>
              <Wand2 className="h-4 w-4" /> Create template survey
            </Button>
          )}
        </CardContent>
        {error && <p className="px-6 pb-4 text-sm text-destructive">{error}</p>}
      </Card>

      <div className="space-y-4">
        <h2 className="text-lg font-semibold">Test runs</h2>
        {!jobs?.length && <p className="text-sm text-muted-foreground">No test runs yet.</p>}
        {jobs?.map((j) => <JobMonitor key={j.id} job={j} />)}
      </div>
    </div>
  );
}
