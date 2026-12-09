"use client";

import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select, Textarea } from "@/components/ui/input";
import { useCreateStudy, useDeleteStudy, useStudies, useUpdateStudy } from "@/hooks/queries";
import { formatCurrency, formatDate } from "@/lib/utils";
import type { Study, StudyStatus } from "@/types/api";

const STATUSES: StudyStatus[] = ["pending", "in_progress", "completed", "rejected", "abandoned"];
const PAYMENT = ["unpaid", "pending", "paid"] as const;

function StudyForm({ onDone }: { onDone: () => void }) {
  const create = useCreateStudy();
  const [f, setF] = useState({ name: "", platform: "prolific", url: "", researcher_name: "",
    estimated_duration_minutes: "", reward_amount: "", currency: "GBP", notes: "" });
  const set = (k: string, v: string) => setF((p) => ({ ...p, [k]: v }));

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    create.mutate(
      {
        name: f.name, platform: f.platform, url: f.url || null,
        researcher_name: f.researcher_name || null,
        estimated_duration_minutes: f.estimated_duration_minutes ? Number(f.estimated_duration_minutes) : null,
        reward_amount: Number(f.reward_amount || 0), currency: f.currency, notes: f.notes || null,
      },
      { onSuccess: onDone }
    );
  };

  return (
    <form onSubmit={submit} className="grid gap-3 rounded-lg border p-4 sm:grid-cols-2">
      <div className="space-y-1">
        <Label>Study name *</Label>
        <Input required value={f.name} onChange={(e) => set("name", e.target.value)} />
      </div>
      <div className="space-y-1">
        <Label>Platform</Label>
        <Select value={f.platform} onChange={(e) => set("platform", e.target.value)}>
          <option value="prolific">Prolific</option>
          <option value="mturk">MTurk</option>
          <option value="usertesting">UserTesting</option>
          <option value="other">Other</option>
        </Select>
      </div>
      <div className="space-y-1">
        <Label>Study URL</Label>
        <Input value={f.url} onChange={(e) => set("url", e.target.value)} placeholder="https://…" />
      </div>
      <div className="space-y-1">
        <Label>Researcher</Label>
        <Input value={f.researcher_name} onChange={(e) => set("researcher_name", e.target.value)} />
      </div>
      <div className="space-y-1">
        <Label>Est. duration (min)</Label>
        <Input type="number" min={0} value={f.estimated_duration_minutes}
          onChange={(e) => set("estimated_duration_minutes", e.target.value)} />
      </div>
      <div className="space-y-1">
        <Label>Reward</Label>
        <Input type="number" min={0} step="0.01" value={f.reward_amount}
          onChange={(e) => set("reward_amount", e.target.value)} />
      </div>
      <div className="space-y-1">
        <Label>Currency</Label>
        <Select value={f.currency} onChange={(e) => set("currency", e.target.value)}>
          <option>GBP</option><option>USD</option><option>EUR</option>
        </Select>
      </div>
      <div className="space-y-1 sm:col-span-2">
        <Label>Notes</Label>
        <Textarea value={f.notes} onChange={(e) => set("notes", e.target.value)} />
      </div>
      <div className="sm:col-span-2 flex gap-2">
        <Button type="submit" disabled={create.isPending}>Add study</Button>
        <Button type="button" variant="outline" onClick={onDone}>Cancel</Button>
      </div>
    </form>
  );
}

function StudyRow({ study }: { study: Study }) {
  const update = useUpdateStudy();
  const del = useDeleteStudy();
  return (
    <tr className="border-b last:border-0">
      <td className="py-2 pr-4 font-medium">{study.name}</td>
      <td className="py-2 pr-4 capitalize">{study.platform}</td>
      <td className="py-2 pr-4">
        <Select value={study.status}
          onChange={(e) => update.mutate({ id: study.id, body: { status: e.target.value } })}>
          {STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
        </Select>
      </td>
      <td className="py-2 pr-4">
        <Select value={study.payment_status}
          onChange={(e) => update.mutate({ id: study.id, body: { payment_status: e.target.value } })}>
          {PAYMENT.map((s) => <option key={s} value={s}>{s}</option>)}
        </Select>
      </td>
      <td className="py-2 pr-4">{formatCurrency(study.reward_amount, study.currency)}</td>
      <td className="py-2 pr-4">{study.estimated_duration_minutes ? `${study.estimated_duration_minutes}m` : "—"}</td>
      <td className="py-2 pr-4">{formatDate(study.completed_at)}</td>
      <td className="py-2">
        <Button variant="ghost" size="icon" onClick={() => del.mutate(study.id)} aria-label="Delete">
          <Trash2 className="h-4 w-4 text-destructive" />
        </Button>
      </td>
    </tr>
  );
}

export default function StudiesPage() {
  const { data: studies, isLoading } = useStudies();
  const [showForm, setShowForm] = useState(false);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Study Tracker</h1>
        <Button onClick={() => setShowForm((s) => !s)}>
          <Plus className="h-4 w-4" /> Record study
        </Button>
      </div>
      <p className="text-sm text-muted-foreground">
        Manually record studies you complete on external platforms. Real paid studies
        must be completed personally on the original platform.
      </p>
      {showForm && <StudyForm onDone={() => setShowForm(false)} />}
      <Card>
        <CardHeader><CardTitle>Your studies</CardTitle></CardHeader>
        <CardContent className="overflow-x-auto">
          {isLoading ? (
            <p className="text-sm text-muted-foreground">Loading…</p>
          ) : !studies?.length ? (
            <p className="text-sm text-muted-foreground">No studies recorded yet.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 pr-4">Name</th><th className="pb-2 pr-4">Platform</th>
                  <th className="pb-2 pr-4">Status</th><th className="pb-2 pr-4">Payment</th>
                  <th className="pb-2 pr-4">Reward</th><th className="pb-2 pr-4">Duration</th>
                  <th className="pb-2 pr-4">Completed</th><th className="pb-2" />
                </tr>
              </thead>
              <tbody>
                {studies.map((s) => <StudyRow key={s.id} study={s} />)}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
      <div className="text-sm">
        <Badge variant={statusVariant("completed")}>Tip</Badge>{" "}
        Mark a study completed to include it in earnings analytics.
      </div>
    </div>
  );
}
