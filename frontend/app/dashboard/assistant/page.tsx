"use client";

import { useState } from "react";
import { Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select, Textarea } from "@/components/ui/input";
import { useUsageStats } from "@/hooks/queries";
import { analyzeUsability, explainQuestion, summarizeText } from "@/services/api";
import { formatCurrency } from "@/lib/utils";

type Mode = "explain" | "summarize" | "usability";

export default function AssistantPage() {
  const [mode, setMode] = useState<Mode>("explain");
  const [input, setInput] = useState("");
  const [context, setContext] = useState("");
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const { data: usage } = useUsageStats();

  const run = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      if (mode === "explain") {
        const r = await explainQuestion(input, context || undefined);
        setResult(
          `${r.explanation}` +
          (r.answer_hint ? `\n\nHint: ${r.answer_hint}` : "") +
          (r.ambiguity_flags.length ? `\n\nAmbiguities: ${r.ambiguity_flags.join(", ")}` : "")
        );
      } else if (mode === "summarize") {
        const r = await summarizeText(input);
        setResult(r.summary);
      } else {
        const questions = input.split("\n").filter(Boolean).map((t, i) => ({ text: t, order_index: i }));
        const r = await analyzeUsability(questions);
        setResult(
          `Overall score: ${r.overall_score}/10\n\n` +
          r.issues.map((i) => `[${i.severity}] ${i.issue} → ${i.suggestion}`).join("\n")
        );
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">AI Assistant</h1>
      {usage && (
        <p className="text-sm text-muted-foreground">
          This month: {usage.calls} calls · {usage.total_tokens.toLocaleString()} tokens ·{" "}
          {formatCurrency(usage.total_cost_usd, "USD")} of {formatCurrency(usage.monthly_budget_usd, "USD")} budget
        </p>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Ask the assistant</CardTitle>
          <CardDescription>
            Explain survey questions, summarize instructions, or analyze a survey for usability issues.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-1">
            <Label>Mode</Label>
            <Select className="w-64" value={mode} onChange={(e) => setMode(e.target.value as Mode)}>
              <option value="explain">Explain a question</option>
              <option value="summarize">Summarize instructions</option>
              <option value="usability">Analyze usability (one question per line)</option>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>{mode === "usability" ? "Questions (one per line)" : "Text"}</Label>
            <Textarea rows={mode === "usability" ? 8 : 4} value={input}
              onChange={(e) => setInput(e.target.value)} required />
          </div>
          {mode === "explain" && (
            <div className="space-y-1">
              <Label>Context (optional)</Label>
              <Input value={context} onChange={(e) => setContext(e.target.value)} />
            </div>
          )}
          <Button onClick={run} disabled={loading || !input}>
            <Sparkles className="h-4 w-4" /> {loading ? "Thinking…" : "Run"}
          </Button>
          {error && <p className="text-sm text-destructive">{error}</p>}
          {result && (
            <pre className="whitespace-pre-wrap rounded-lg border bg-muted/40 p-4 text-sm">{result}</pre>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
