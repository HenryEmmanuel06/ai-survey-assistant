"use client";

import { Square } from "lucide-react";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useSessions, useTerminateSession } from "@/hooks/queries";
import { formatDate } from "@/lib/utils";

export default function SessionsPage() {
  const { data: sessions, isLoading } = useSessions();
  const terminate = useTerminateSession();

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Browser Sessions</h1>
      <Card>
        <CardHeader><CardTitle>Automation browser sessions</CardTitle></CardHeader>
        <CardContent className="overflow-x-auto">
          {isLoading ? (
            <p className="text-sm text-muted-foreground">Loading…</p>
          ) : !sessions?.length ? (
            <p className="text-sm text-muted-foreground">No browser sessions yet.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 pr-4">Started</th><th className="pb-2 pr-4">Domain</th>
                  <th className="pb-2 pr-4">URL</th><th className="pb-2 pr-4">Status</th>
                  <th className="pb-2 pr-4">Ended</th><th className="pb-2" />
                </tr>
              </thead>
              <tbody>
                {sessions.map((s) => (
                  <tr key={s.id} className="border-b last:border-0">
                    <td className="py-2 pr-4">{formatDate(s.started_at)}</td>
                    <td className="py-2 pr-4">{s.domain ?? "—"}</td>
                    <td className="max-w-[260px] truncate py-2 pr-4">{s.start_url ?? "—"}</td>
                    <td className="py-2 pr-4"><Badge variant={statusVariant(s.status)}>{s.status}</Badge></td>
                    <td className="py-2 pr-4">{formatDate(s.ended_at)}</td>
                    <td className="py-2">
                      {["starting", "active", "paused"].includes(s.status) && (
                        <Button size="sm" variant="outline" onClick={() => terminate.mutate(s.id)}>
                          <Square className="h-3 w-3" /> Terminate
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
