"use client";

import { Download } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useResearchAnalytics, useResults, useSkipped } from "@/hooks/queries";
import { exportUrl } from "@/services/api";
import { formatCurrency, formatDate, formatDuration } from "@/lib/utils";

function Stat({ title, value, hint }: { title: string; value: string | number; hint?: string }) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{value}</div>
        {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
      </CardContent>
    </Card>
  );
}

export default function ResearchAnalyticsPage() {
  const { data: a } = useResearchAnalytics();
  const { data: results } = useResults();
  const { data: skipped } = useSkipped();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Research Analytics</h1>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => window.open(exportUrl("csv"), "_blank")}>
            <Download className="h-4 w-4" /> CSV
          </Button>
          <Button variant="outline" size="sm" onClick={() => window.open(exportUrl("json"), "_blank")}>
            <Download className="h-4 w-4" /> JSON
          </Button>
        </div>
      </div>
      <p className="text-sm text-muted-foreground">
        All responses in exported reports are synthetic test data generated within
        authorized environments.
      </p>

      {a ? (
        <>
          <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-5">
            <Stat title="Discovered" value={a.surveys_discovered} />
            <Stat title="Eligible" value={a.surveys_eligible} />
            <Stat title="Completed" value={a.surveys_completed} />
            <Stat title="Failed" value={a.surveys_failed} />
            <Stat title="Skipped" value={a.surveys_skipped} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat title="Avg completion" value={formatDuration(a.avg_completion_seconds)} />
            <Stat title="Classification accuracy"
              value={`${Math.round(a.question_classification_accuracy * 100)}%`} />
            <Stat title="Validation accuracy"
              value={`${Math.round(a.response_validation_accuracy * 100)}%`} />
            <Stat title="AI consumption"
              value={formatCurrency(a.ai_cost_usd, "USD")}
              hint={`${a.ai_tokens_used.toLocaleString()} tokens`} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Skip reasons</CardTitle></CardHeader>
              <CardContent>
                {Object.keys(a.skip_reasons).length === 0 ? (
                  <p className="text-sm text-muted-foreground">No skips recorded.</p>
                ) : (
                  <ul className="space-y-1 text-sm">
                    {Object.entries(a.skip_reasons).map(([reason, count]) => (
                      <li key={reason} className="flex justify-between">
                        <span>{reason.replaceAll("_", " ")}</span>
                        <Badge variant="secondary">{count}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
            <Stat title="Human interventions" value={a.human_interventions}
              hint="Manual review approvals and session interventions" />
          </div>
        </>
      ) : (
        <p className="text-sm text-muted-foreground">Loading analytics…</p>
      )}

      <Card>
        <CardHeader><CardTitle>Test results</CardTitle></CardHeader>
        <CardContent className="overflow-x-auto">
          {!results?.length ? (
            <p className="text-sm text-muted-foreground">No results yet.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 pr-4">Result</th><th className="pb-2 pr-4">Status</th>
                  <th className="pb-2 pr-4">Duration</th><th className="pb-2 pr-4">Synthetic</th>
                  <th className="pb-2">Started</th>
                </tr>
              </thead>
              <tbody>
                {results.map((r) => (
                  <tr key={r.id} className="border-b last:border-0">
                    <td className="py-2 pr-4 font-mono text-xs">{r.id.slice(0, 8)}</td>
                    <td className="py-2 pr-4"><Badge variant="secondary">{r.status}</Badge></td>
                    <td className="py-2 pr-4">{r.duration_seconds ? formatDuration(r.duration_seconds) : "—"}</td>
                    <td className="py-2 pr-4">{r.synthetic_answers_flag ? "yes" : "no"}</td>
                    <td className="py-2">{formatDate(r.started_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      {skipped && skipped.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Skipped surveys</CardTitle></CardHeader>
          <CardContent>
            <ul className="space-y-1 text-sm">
              {skipped.slice(0, 20).map((s) => (
                <li key={s.id} className="flex justify-between">
                  <span>{s.reason}</span>
                  <span className="text-xs text-muted-foreground">{formatDate(s.created_at)}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
