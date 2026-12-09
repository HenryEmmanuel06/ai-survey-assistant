"use client";

import { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import {
  useCreateTestProfile,
  useDeleteTestProfile,
  useDomains,
  useProfile,
  useSettings,
  useTestProfiles,
  useUpdateProfile,
  useUpdateSettings,
} from "@/hooks/queries";
import { useTheme } from "next-themes";

function ProfileSection() {
  const { data: profile } = useProfile();
  const update = useUpdateProfile();
  const [name, setName] = useState("");
  useEffect(() => { if (profile) setName(profile.full_name ?? ""); }, [profile]);

  return (
    <Card>
      <CardHeader><CardTitle>Profile</CardTitle><CardDescription>{profile?.email}</CardDescription></CardHeader>
      <CardContent className="flex items-end gap-3">
        <div className="space-y-1">
          <Label>Full name</Label>
          <Input className="w-72" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <Button onClick={() => update.mutate({ full_name: name })} disabled={update.isPending}>Save</Button>
        <Badge variant={profile?.role === "admin" ? "default" : "secondary"}>{profile?.role}</Badge>
      </CardContent>
    </Card>
  );
}

function PreferencesSection() {
  const { data: settings } = useSettings();
  const update = useUpdateSettings();
  const { theme, setTheme } = useTheme();

  return (
    <Card>
      <CardHeader><CardTitle>Preferences</CardTitle></CardHeader>
      <CardContent className="flex flex-wrap items-end gap-4">
        <div className="space-y-1">
          <Label>Theme</Label>
          <Select className="w-40" value={theme} onChange={(e) => {
              const v = e.target.value as "light" | "dark" | "system";
              setTheme(v);
              update.mutate({ theme: v });
            }}>
            <option value="system">System</option>
            <option value="light">Light</option>
            <option value="dark">Dark</option>
          </Select>
        </div>
        <div className="space-y-1">
          <Label>Preferred AI provider</Label>
          <Select className="w-40" value={settings?.preferred_ai_provider ?? "auto"}
            onChange={(e) => update.mutate({ preferred_ai_provider: e.target.value === "auto" ? null : e.target.value as "openai" | "gemini" })}>
            <option value="auto">System default</option>
            <option value="openai">OpenAI</option>
            <option value="gemini">Gemini</option>
          </Select>
        </div>
        <div className="space-y-1">
          <Label>Monthly AI budget (USD)</Label>
          <Input className="w-32" type="number" min={0} step="1" defaultValue={settings?.monthly_ai_budget_usd}
            onBlur={(e) => update.mutate({ monthly_ai_budget_usd: Number(e.target.value) })} />
        </div>
      </CardContent>
    </Card>
  );
}

function TestProfilesSection() {
  const { data: profiles } = useTestProfiles();
  const create = useCreateTestProfile();
  const del = useDeleteTestProfile();
  const [name, setName] = useState("");
  const [age, setAge] = useState("");
  const [country, setCountry] = useState("");

  const add = () => {
    if (!name) return;
    create.mutate({ name, demographics: { age: age ? Number(age) : undefined, country: country || undefined } },
      { onSuccess: () => { setName(""); setAge(""); setCountry(""); } });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Synthetic test profiles</CardTitle>
        <CardDescription>Personas used by the automation engine when completing mock surveys</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap items-end gap-3">
          <div className="space-y-1"><Label>Name</Label><Input value={name} onChange={(e) => setName(e.target.value)} /></div>
          <div className="space-y-1"><Label>Age</Label><Input className="w-24" type="number" value={age} onChange={(e) => setAge(e.target.value)} /></div>
          <div className="space-y-1"><Label>Country</Label><Input value={country} onChange={(e) => setCountry(e.target.value)} /></div>
          <Button onClick={add} disabled={create.isPending}>Add persona</Button>
        </div>
        <ul className="space-y-2">
          {profiles?.map((p) => (
            <li key={p.id} className="flex items-center justify-between rounded-md border p-2 text-sm">
              <span>{p.name} — {JSON.stringify(p.demographics)}</span>
              <Button variant="ghost" size="icon" onClick={() => del.mutate(p.id)}>
                <Trash2 className="h-4 w-4 text-destructive" />
              </Button>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

function DomainsSection() {
  const { data: domains } = useDomains();
  return (
    <Card>
      <CardHeader>
        <CardTitle>Allowed automation domains</CardTitle>
        <CardDescription>
          The browser engine can only navigate to these domains. Managed by administrators.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="flex flex-wrap gap-2">
          {domains?.map((d) => (
            <Badge key={d.id} variant={d.enabled ? "default" : "muted"}>{d.domain}</Badge>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

export default function SettingsPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Settings</h1>
      <ProfileSection />
      <PreferencesSection />
      <TestProfilesSection />
      <DomainsSection />
    </div>
  );
}
