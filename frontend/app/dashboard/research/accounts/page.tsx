"use client";

import { useState } from "react";
import { KeyRound, Plug, Trash2, Unplug, RefreshCw } from "lucide-react";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Textarea } from "@/components/ui/input";
import {
  useAddApprovedStudy,
  useApprovedStudies,
  useAuthorizations,
  useConnectAccount,
  useCreateAuthorization,
  useCreateResearchAccount,
  useDeleteResearchAccount,
  useDisconnectAccount,
  useReauthAccount,
  useRemoveApprovedStudy,
  useResearchAccounts,
} from "@/hooks/queries";
import { formatDate } from "@/lib/utils";
import type { ResearchAccount } from "@/types/api";

function ConnectForm({ account }: { account: ResearchAccount }) {
  const connect = useConnectAccount();
  const reauth = useReauthAccount();
  const [token, setToken] = useState("");
  const reauthNeeded = account.status === "expired";
  const mut = reauthNeeded ? reauth : connect;

  return (
    <form
      className="flex items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        mut.mutate({ id: account.id, token }, { onSuccess: () => setToken("") });
      }}
    >
      <div className="space-y-1">
        <Label>{reauthNeeded ? "Reauthentication token" : "Environment token"}</Label>
        <Input type="password" required value={token}
          placeholder="Issued by the approved environment"
          onChange={(e) => setToken(e.target.value)} />
      </div>
      <Button type="submit" size="sm" disabled={mut.isPending}>
        <Plug className="h-3 w-3" /> {reauthNeeded ? "Reauthenticate" : "Connect"}
      </Button>
    </form>
  );
}

function AuthorizationForm({ accountId }: { accountId: string }) {
  const create = useCreateAuthorization();
  const [f, setF] = useState({ reference: "", scope_description: "", origins: "", studies: "" });
  return (
    <form
      className="space-y-2 rounded-md border p-3"
      onSubmit={(e) => {
        e.preventDefault();
        create.mutate({
          id: accountId,
          body: {
            reference: f.reference,
            scope_description: f.scope_description,
            allowed_origins: f.origins.split(",").map((s) => s.trim()).filter(Boolean),
            approved_study_ids: f.studies.split(",").map((s) => s.trim()).filter(Boolean),
          },
        }, { onSuccess: () => setF({ reference: "", scope_description: "", origins: "", studies: "" }) });
      }}
    >
      <p className="text-sm font-medium">Record authorization scope</p>
      <div className="grid gap-2 sm:grid-cols-2">
        <Input required placeholder="Authorization reference (doc/grant ID)" value={f.reference}
          onChange={(e) => setF({ ...f, reference: e.target.value })} />
        <Input placeholder="Allowed origins (comma-separated)" value={f.origins}
          onChange={(e) => setF({ ...f, origins: e.target.value })} />
      </div>
      <Textarea required placeholder="Scope description" value={f.scope_description}
        onChange={(e) => setF({ ...f, scope_description: e.target.value })} />
      <Input placeholder="Approved study IDs (comma-separated)" value={f.studies}
        onChange={(e) => setF({ ...f, studies: e.target.value })} />
      <Button type="submit" size="sm" disabled={create.isPending}>Record authorization</Button>
    </form>
  );
}

function AccountCard({ account }: { account: ResearchAccount }) {
  const del = useDeleteResearchAccount();
  const disconnect = useDisconnectAccount();
  const { data: auths } = useAuthorizations(account.id);

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <div>
          <CardTitle className="text-base">{account.label}</CardTitle>
          <CardDescription>
            {account.environment} · {account.base_url ?? "no base URL"} ·
            connected {formatDate(account.connected_at)}
            {account.session_expires_at && ` · session expires ${formatDate(account.session_expires_at)}`}
          </CardDescription>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={statusVariant(account.status)}>{account.status}</Badge>
          {account.status === "connected" && (
            <Button size="sm" variant="outline" onClick={() => disconnect.mutate(account.id)}>
              <Unplug className="h-3 w-3" /> Disconnect
            </Button>
          )}
          <Button size="sm" variant="ghost" onClick={() => del.mutate(account.id)}>
            <Trash2 className="h-4 w-4 text-destructive" />
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        {account.last_error && <p className="text-sm text-destructive">{account.last_error}</p>}
        {account.status !== "connected" && <ConnectForm account={account} />}
        <AuthorizationForm accountId={account.id} />
        {auths?.length ? (
          <ul className="space-y-1 text-sm">
            {auths.map((a) => (
              <li key={a.id} className="rounded-md border p-2">
                <p className="font-medium">{a.reference}</p>
                <p className="text-muted-foreground">{a.scope_description}</p>
                <p className="text-xs text-muted-foreground">
                  origins: {a.allowed_origins.join(", ") || "—"} · studies:{" "}
                  {a.approved_study_ids.join(", ") || "—"}
                </p>
              </li>
            ))}
          </ul>
        ) : null}
      </CardContent>
    </Card>
  );
}

function ApprovedStudiesSection() {
  const { data: studies } = useApprovedStudies();
  const add = useAddApprovedStudy();
  const remove = useRemoveApprovedStudy();
  const [f, setF] = useState({ study_identifier: "", name: "", notes: "" });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Approved studies</CardTitle>
        <CardDescription>
          Explicit allowlist of study identifiers within the authorized research scope.
          Studies outside this list are rejected by the automation engine.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => {
          e.preventDefault();
          add.mutate(f, { onSuccess: () => setF({ study_identifier: "", name: "", notes: "" }) });
        }}>
          <Input required placeholder="Study identifier" value={f.study_identifier}
            onChange={(e) => setF({ ...f, study_identifier: e.target.value })} />
          <Input required placeholder="Display name" value={f.name}
            onChange={(e) => setF({ ...f, name: e.target.value })} />
          <Input placeholder="Notes" value={f.notes}
            onChange={(e) => setF({ ...f, notes: e.target.value })} />
          <Button type="submit" size="sm" disabled={add.isPending}>Approve study</Button>
        </form>
        <ul className="space-y-1 text-sm">
          {studies?.map((s) => (
            <li key={s.id} className="flex items-center justify-between rounded-md border p-2">
              <span>
                <Badge variant={s.enabled ? "success" : "muted"}>{s.enabled ? "enabled" : "disabled"}</Badge>{" "}
                {s.name} <span className="text-muted-foreground">({s.study_identifier})</span>
              </span>
              <Button size="sm" variant="ghost" onClick={() => remove.mutate(s.id)}>
                <Trash2 className="h-3 w-3 text-destructive" />
              </Button>
            </li>
          ))}
          {!studies?.length && (
            <p className="text-muted-foreground">No approved studies yet.</p>
          )}
        </ul>
      </CardContent>
    </Card>
  );
}

export default function ResearchAccountsPage() {
  const { data: accounts } = useResearchAccounts();
  const create = useCreateResearchAccount();
  const [f, setF] = useState({ label: "", base_url: "" });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Research Accounts</h1>
      <p className="text-sm text-muted-foreground">
        Manage authorized test accounts and the recorded scope of research authorization.
        Credentials are encrypted server-side and never stored in plaintext or shown again.
      </p>

      <Card>
        <CardHeader><CardTitle>Add authorized test account</CardTitle></CardHeader>
        <CardContent>
          <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => {
            e.preventDefault();
            create.mutate(
              { label: f.label, environment: "sandbox", base_url: f.base_url || undefined },
              { onSuccess: () => setF({ label: "", base_url: "" }) }
            );
          }}>
            <div className="space-y-1">
              <Label>Label</Label>
              <Input required value={f.label} placeholder="QA research account 1"
                onChange={(e) => setF({ ...f, label: e.target.value })} />
            </div>
            <div className="space-y-1">
              <Label>Environment URL</Label>
              <Input value={f.base_url} placeholder="https://sandbox.example.org"
                onChange={(e) => setF({ ...f, base_url: e.target.value })} />
            </div>
            <Button type="submit" disabled={create.isPending}>
              <KeyRound className="h-4 w-4" /> Add account
            </Button>
          </form>
        </CardContent>
      </Card>

      {!accounts?.length ? (
        <p className="text-sm text-muted-foreground">No research accounts yet.</p>
      ) : (
        <div className="space-y-4">
          {accounts.map((a) => <AccountCard key={a.id} account={a} />)}
        </div>
      )}

      <ApprovedStudiesSection />

      <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-muted-foreground">
        <RefreshCw className="mr-1 inline h-4 w-4" />
        When a session expires the account moves to <Badge variant="destructive">expired</Badge> —
        reauthenticate with a fresh environment token before starting new sessions.
      </div>
    </div>
  );
}
