"use client";

import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { useCreateEarning, useDeleteEarning, useEarnings, useEarningsSummary, useStudies } from "@/hooks/queries";
import { formatCurrency, formatDate } from "@/lib/utils";
import { Badge, statusVariant } from "@/components/ui/badge";

type Period = "daily" | "weekly" | "monthly";

export default function EarningsPage() {
  const { data: summary } = useEarningsSummary();
  const { data: earnings } = useEarnings();
  const { data: studies } = useStudies();
  const create = useCreateEarning();
  const del = useDeleteEarning();
  const [period, setPeriod] = useState<Period>("weekly");
  const [showForm, setShowForm] = useState(false);
  const [f, setF] = useState({ amount: "", currency: "GBP", study_id: "", status: "pending" });

  const chartData = (summary?.[period] ?? []).map((p) => ({ period: p.period, total: p.total }));

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    create.mutate(
      {
        amount: Number(f.amount),
        currency: f.currency,
        study_id: f.study_id || null,
        status: f.status as "pending" | "paid" | "unpaid",
      },
      { onSuccess: () => { setShowForm(false); setF({ amount: "", currency: "GBP", study_id: "", status: "pending" }); } }
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Earnings Tracker</h1>
        <Button onClick={() => setShowForm((s) => !s)}><Plus className="h-4 w-4" /> Record earning</Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm text-muted-foreground">Total earned</CardTitle></CardHeader>
          <CardContent><p className="text-2xl font-bold">{formatCurrency(summary?.total_earned ?? 0, summary?.currency)}</p></CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm text-muted-foreground">This month</CardTitle></CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">
              {formatCurrency(summary?.monthly.at(-1)?.total ?? 0, summary?.currency)}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm text-muted-foreground">Entries</CardTitle></CardHeader>
          <CardContent><p className="text-2xl font-bold">{earnings?.length ?? 0}</p></CardContent>
        </Card>
      </div>

      {showForm && (
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3 rounded-lg border p-4">
          <div className="space-y-1">
            <Label>Amount *</Label>
            <Input type="number" min={0} step="0.01" required value={f.amount}
              onChange={(e) => setF({ ...f, amount: e.target.value })} />
          </div>
          <div className="space-y-1">
            <Label>Currency</Label>
            <Select value={f.currency} onChange={(e) => setF({ ...f, currency: e.target.value })}>
              <option>GBP</option><option>USD</option><option>EUR</option>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>Linked study</Label>
            <Select className="w-56" value={f.study_id} onChange={(e) => setF({ ...f, study_id: e.target.value })}>
              <option value="">None</option>
              {studies?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </Select>
          </div>
          <div className="space-y-1">
            <Label>Status</Label>
            <Select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
              <option value="pending">Pending</option>
              <option value="paid">Paid</option>
            </Select>
          </div>
          <Button type="submit" disabled={create.isPending}>Save</Button>
        </form>
      )}

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Earnings over time</CardTitle>
          <Select className="w-32" value={period} onChange={(e) => setPeriod(e.target.value as Period)}>
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
          </Select>
        </CardHeader>
        <CardContent className="h-72">
          {chartData.length === 0 ? (
            <p className="text-sm text-muted-foreground">No earnings recorded yet.</p>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="period" fontSize={12} />
                <YAxis fontSize={12} />
                <Tooltip formatter={(v) => formatCurrency(Number(v), summary?.currency)} />
                <Bar dataKey="total" fill="hsl(var(--primary))" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Entries</CardTitle></CardHeader>
        <CardContent className="overflow-x-auto">
          {!earnings?.length ? (
            <p className="text-sm text-muted-foreground">No earnings recorded yet.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 pr-4">Date</th><th className="pb-2 pr-4">Amount</th>
                  <th className="pb-2 pr-4">Status</th><th className="pb-2 pr-4">Source</th><th className="pb-2" />
                </tr>
              </thead>
              <tbody>
                {earnings.map((e) => (
                  <tr key={e.id} className="border-b last:border-0">
                    <td className="py-2 pr-4">{formatDate(e.earned_at)}</td>
                    <td className="py-2 pr-4">{formatCurrency(e.amount, e.currency)}</td>
                    <td className="py-2 pr-4"><Badge variant={statusVariant(e.status)}>{e.status}</Badge></td>
                    <td className="py-2 pr-4">{e.source}</td>
                    <td className="py-2">
                      <Button variant="ghost" size="icon" onClick={() => del.mutate(e.id)}>
                        <Trash2 className="h-4 w-4 text-destructive" />
                      </Button>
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
