"use client";

import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import {
  useCreateSyntheticProfile,
  useDeleteSyntheticProfile,
  useSyntheticProfiles,
} from "@/hooks/queries";

const AGE_RANGES = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"];
const EMPLOYMENT = ["employed_full_time", "employed_part_time", "self_employed", "student", "retired", "unemployed"];
const EDUCATION = ["high_school", "some_college", "bachelor", "master", "doctorate", "other"];

function ProfileForm({ onDone }: { onDone: () => void }) {
  const create = useCreateSyntheticProfile();
  const [f, setF] = useState({
    name: "", age_range: "25-34", country: "", occupation: "", education: "bachelor",
    employment_status: "employed_full_time", interests: "", household: "", tech_usage: "",
  });
  const set = (k: string, v: string) => setF((p) => ({ ...p, [k]: v }));

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    create.mutate({
      name: f.name, age_range: f.age_range, country: f.country || null,
      occupation: f.occupation || null, education: f.education,
      employment_status: f.employment_status,
      interests: f.interests.split(",").map((s) => s.trim()).filter(Boolean),
      household: f.household ? JSON.parse(f.household) : {},
      tech_usage: f.tech_usage ? JSON.parse(f.tech_usage) : {},
    }, { onSuccess: onDone });
  };

  return (
    <form onSubmit={submit} className="grid gap-3 rounded-lg border p-4 sm:grid-cols-3">
      <div className="space-y-1"><Label>Name *</Label>
        <Input required value={f.name} onChange={(e) => set("name", e.target.value)} /></div>
      <div className="space-y-1"><Label>Age range</Label>
        <Select value={f.age_range} onChange={(e) => set("age_range", e.target.value)}>
          {AGE_RANGES.map((r) => <option key={r}>{r}</option>)}
        </Select></div>
      <div className="space-y-1"><Label>Country</Label>
        <Input value={f.country} onChange={(e) => set("country", e.target.value)} /></div>
      <div className="space-y-1"><Label>Occupation</Label>
        <Input value={f.occupation} onChange={(e) => set("occupation", e.target.value)} /></div>
      <div className="space-y-1"><Label>Education</Label>
        <Select value={f.education} onChange={(e) => set("education", e.target.value)}>
          {EDUCATION.map((r) => <option key={r}>{r}</option>)}
        </Select></div>
      <div className="space-y-1"><Label>Employment</Label>
        <Select value={f.employment_status} onChange={(e) => set("employment_status", e.target.value)}>
          {EMPLOYMENT.map((r) => <option key={r}>{r.replaceAll("_", " ")}</option>)}
        </Select></div>
      <div className="space-y-1 sm:col-span-2"><Label>Interests (comma-separated)</Label>
        <Input value={f.interests} onChange={(e) => set("interests", e.target.value)} /></div>
      <div className="space-y-1"><Label>Household (JSON)</Label>
        <Input value={f.household} placeholder='{"size": 2, "children": 0}'
          onChange={(e) => set("household", e.target.value)} /></div>
      <div className="space-y-1"><Label>Tech usage (JSON)</Label>
        <Input value={f.tech_usage} placeholder='{"devices": ["laptop"], "os": "windows"}'
          onChange={(e) => set("tech_usage", e.target.value)} /></div>
      <div className="flex items-end gap-2">
        <Button type="submit" disabled={create.isPending}>Create persona</Button>
        <Button type="button" variant="outline" onClick={onDone}>Cancel</Button>
      </div>
    </form>
  );
}

export default function SyntheticProfilesPage() {
  const { data: profiles } = useSyntheticProfiles();
  const del = useDeleteSyntheticProfile();
  const [showForm, setShowForm] = useState(false);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Synthetic Participant Profiles</h1>
        <Button onClick={() => setShowForm((s) => !s)}>
          <Plus className="h-4 w-4" /> New persona
        </Button>
      </div>
      <p className="text-sm text-muted-foreground">
        Research personas used to generate consistent synthetic responses during
        testing sessions. All answers are flagged as synthetic in research reports.
      </p>
      {showForm && <ProfileForm onDone={() => setShowForm(false)} />}

      {!profiles?.length ? (
        <p className="text-sm text-muted-foreground">No synthetic profiles yet.</p>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {profiles.map((p) => (
            <Card key={p.id}>
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle className="text-base">{p.name}</CardTitle>
                  <CardDescription>
                    {p.age_range ?? "—"} · {p.country ?? "—"} · {p.occupation ?? "—"}
                  </CardDescription>
                </div>
                <Button size="sm" variant="ghost" onClick={() => del.mutate(p.id)}>
                  <Trash2 className="h-4 w-4 text-destructive" />
                </Button>
              </CardHeader>
              <CardContent className="space-y-1 text-sm">
                <p><span className="text-muted-foreground">Education:</span> {p.education ?? "—"}</p>
                <p><span className="text-muted-foreground">Employment:</span> {p.employment_status?.replaceAll("_", " ") ?? "—"}</p>
                <p>
                  <span className="text-muted-foreground">Interests:</span>{" "}
                  {p.interests.map((i) => <Badge key={i} variant="secondary" className="mr-1">{i}</Badge>)}
                  {!p.interests.length && "—"}
                </p>
                <p className="text-xs text-muted-foreground">
                  household {JSON.stringify(p.household)} · tech {JSON.stringify(p.tech_usage)}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
