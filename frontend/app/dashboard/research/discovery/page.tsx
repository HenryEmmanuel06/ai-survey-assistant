"use client";

import { Camera, Mic, RefreshCw, Upload, UserCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { useDiscoveries, useRunDiscovery, useSurveyFilters, useUpdateSurveyFilters } from "@/hooks/queries";
import { formatDate } from "@/lib/utils";
import type { Discovery } from "@/types/api";

function Flag({ on, label }: { on: boolean; label: string }) {
  return on ? <Badge variant="destructive">{label}</Badge> : null;
}

function DiscoveryCard({ d }: { d: Discovery }) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <div>
          <CardTitle className="text-base">{d.title}</CardTitle>
          <CardDescription>{d.external_id} · {d.estimated_duration_minutes ?? "?"} min</CardDescription>
        </div>
        <Badge variant={
          d.eligibility === "eligible" ? "success"
          : d.eligibility === "ineligible" ? "destructive"
          : "secondary"
        }>
          {d.eligibility} ({Math.round(d.eligibility_confidence * 100)}%)
        </Badge>
      </CardHeader>
      <CardContent className="space-y-2 text-sm">
        {d.description && <p className="text-muted-foreground">{d.description}</p>}
        <div className="flex flex-wrap gap-1">
          <Flag on={d.requires_camera} label="camera" />
          <Flag on={d.requires_microphone} label="microphone" />
          <Flag on={d.requires_audio_recording} label="audio rec." />
          <Flag on={d.requires_video_recording} label="video rec." />
          <Flag on={d.requires_file_upload} label="file upload" />
          <Flag on={d.requires_external_software} label="ext. software" />
          <Flag on={d.requires_identity} label="identity" />
        </div>
        {d.question_categories.length > 0 && (
          <p className="text-xs text-muted-foreground">
            question types: {d.question_categories.join(", ")}
          </p>
        )}
        <p className="text-xs text-muted-foreground truncate">
          {d.url} · discovered {formatDate(d.discovered_at)}
        </p>
      </CardContent>
    </Card>
  );
}

function FiltersCard() {
  const { data: filters } = useSurveyFilters();
  const update = useUpdateSurveyFilters();
  if (!filters) return null;

  const toggles: { key: keyof typeof filters; label: string; icon: React.ReactNode }[] = [
    { key: "skip_camera", label: "Skip camera surveys", icon: <Camera className="h-3 w-3" /> },
    { key: "skip_microphone", label: "Skip microphone surveys", icon: <Mic className="h-3 w-3" /> },
    { key: "skip_audio_recording", label: "Skip audio recording", icon: <Mic className="h-3 w-3" /> },
    { key: "skip_video_recording", label: "Skip video recording", icon: <Camera className="h-3 w-3" /> },
    { key: "skip_file_uploads", label: "Skip file uploads", icon: <Upload className="h-3 w-3" /> },
    { key: "skip_external_software", label: "Skip external software", icon: <Upload className="h-3 w-3" /> },
    { key: "skip_identity_verification", label: "Skip identity verification", icon: <UserCheck className="h-3 w-3" /> },
  ];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Survey filters</CardTitle>
        <CardDescription>
          Deterministic exclusion rules. Surveys with undetermined requirements
          are paused for administrator review.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-2 sm:grid-cols-2">
          {toggles.map(({ key, label, icon }) => (
            <label key={key} className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={Boolean(filters[key])}
                onChange={(e) => update.mutate({ [key]: e.target.checked })}
                className="h-4 w-4 accent-primary" />
              {icon} {label}
            </label>
          ))}
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <div className="space-y-1">
            <Label>Max duration (min)</Label>
            <Input type="number" min={1} className="w-28" defaultValue={filters.max_survey_duration_minutes}
              onBlur={(e) => update.mutate({ max_survey_duration_minutes: Number(e.target.value) })} />
          </div>
          <div className="space-y-1">
            <Label>Max sessions/day</Label>
            <Input type="number" min={1} className="w-28" defaultValue={filters.max_sessions_per_day}
              onBlur={(e) => update.mutate({ max_sessions_per_day: Number(e.target.value) })} />
          </div>
          <div className="space-y-1">
            <Label>Min AI confidence</Label>
            <Select className="w-28" defaultValue={String(filters.min_ai_confidence)}
              onChange={(e) => update.mutate({ min_ai_confidence: Number(e.target.value) })}>
              {[0.9, 0.85, 0.8, 0.7, 0.5].map((v) => <option key={v} value={v}>{v}</option>)}
            </Select>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export default function DiscoveryPage() {
  const { data: discoveries } = useDiscoveries();
  const run = useRunDiscovery();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Discovery & Filters</h1>
        <Button onClick={() => run.mutate()} disabled={run.isPending}>
          <RefreshCw className={`h-4 w-4 ${run.isPending ? "animate-spin" : ""}`} />
          {run.isPending ? "Discovering…" : "Run discovery"}
        </Button>
      </div>
      {run.data && (
        <p className="text-sm text-muted-foreground">
          Discovery via <strong>{run.data.source}</strong>: {run.data.discovered} new,{" "}
          {run.data.updated} updated.
        </p>
      )}

      <FiltersCard />

      {!discoveries?.length ? (
        <p className="text-sm text-muted-foreground">
          No surveys discovered yet — run discovery (uses the internal simulator when no
          environment endpoint is configured).
        </p>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {discoveries.map((d) => <DiscoveryCard key={d.id} d={d} />)}
        </div>
      )}
    </div>
  );
}
