"use client";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useActivity } from "@/hooks/queries";
import { formatDate } from "@/lib/utils";

export default function ActivityPage() {
  const { data: logs, isLoading } = useActivity();

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Activity Logs</h1>
      <Card>
        <CardHeader><CardTitle>Recent activity</CardTitle></CardHeader>
        <CardContent>
          {isLoading ? (
            <p className="text-sm text-muted-foreground">Loading…</p>
          ) : !logs?.length ? (
            <p className="text-sm text-muted-foreground">No activity recorded yet.</p>
          ) : (
            <ul className="space-y-2">
              {logs.map((l) => (
                <li key={l.id} className="flex items-center gap-3 border-b pb-2 text-sm last:border-0">
                  <Badge variant="muted" className="shrink-0">{l.type}</Badge>
                  <span className="flex-1">{l.message}</span>
                  <span className="shrink-0 text-xs text-muted-foreground">{formatDate(l.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
