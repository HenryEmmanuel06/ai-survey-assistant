"use client";

import { Activity, Bot, CheckCircle2, ClipboardList, Clock, DollarSign, FlaskConical, Monitor } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useOverview } from "@/hooks/queries";
import { formatCurrency, formatDate } from "@/lib/utils";

function StatCard({ title, value, icon: Icon, hint }: {
  title: string; value: string | number; icon: React.ComponentType<{ className?: string }>; hint?: string;
}) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
        <Icon className="h-4 w-4 text-muted-foreground" />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{value}</div>
        {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
      </CardContent>
    </Card>
  );
}

export default function OverviewPage() {
  const { data, isLoading } = useOverview();

  if (isLoading || !data) {
    return <p className="text-muted-foreground">Loading overview…</p>;
  }

  const successPct = Math.round(data.automation_success_rate * 100);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Overview</h1>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard title="Studies recorded" value={data.studies_total} icon={ClipboardList} />
        <StatCard title="Completed" value={data.studies_completed} icon={CheckCircle2}
          hint={`${data.studies_pending} pending`} />
        <StatCard title="Earnings" value={formatCurrency(data.total_earnings, data.currency)} icon={DollarSign} />
        <StatCard title="Active sessions" value={data.active_sessions} icon={Monitor} />
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard title="AI tokens used" value={data.ai_tokens_used.toLocaleString()} icon={Bot}
          hint={`${formatCurrency(data.ai_cost_usd, "USD")} spent`} />
        <StatCard title="Automation success" value={`${successPct}%`} icon={FlaskConical}
          hint={`${data.automation_runs} runs · ${data.automation_failures} failures`} />
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">Recent activity</CardTitle>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            {data.recent_activity.length === 0 ? (
              <p className="text-sm text-muted-foreground">No activity yet</p>
            ) : (
              <ul className="space-y-2">
                {data.recent_activity.slice(0, 5).map((a) => (
                  <li key={a.id} className="flex items-start gap-2 text-sm">
                    <Badge variant="muted" className="shrink-0">{a.type}</Badge>
                    <span className="line-clamp-2">{a.message}</span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
