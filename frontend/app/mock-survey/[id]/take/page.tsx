"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import type { MockSurvey, QuestionOption, SurveyQuestion } from "@/types/api";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

type Answers = Record<string, string | string[] | Record<string, string>>;

/**
 * Public mock-survey runner page.
 * Renders questions with data-question-id / data-question-type attributes so the
 * backend Playwright engine can detect and answer them. Not authenticated —
 * it only serves synthetic test surveys.
 */
export default function TakeSurveyPage() {
  const { id } = useParams<{ id: string }>();
  const [survey, setSurvey] = useState<MockSurvey | null>(null);
  const [questions, setQuestions] = useState<SurveyQuestion[]>([]);
  const [answers, setAnswers] = useState<Answers>({});
  const [page, setPage] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<{ ok: boolean; errors: { question_id: string; message: string }[] } | null>(null);

  useEffect(() => {
    fetch(`${API_URL}/public/mock-surveys/${id}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error("Survey not found"))))
      .then((d) => { setSurvey(d.survey); setQuestions(d.questions); })
      .catch((e) => setError(e.message));
  }, [id]);

  if (error) return <main className="p-8"><p className="text-destructive">{error}</p></main>;
  if (!survey) return <main className="p-8"><p>Loading survey…</p></main>;
  if (done) {
    return (
      <main className="mx-auto max-w-xl p-8" data-testid="survey-result">
        <h1 className="text-xl font-bold">{done.ok ? "Thank you!" : "Submission has errors"}</h1>
        {done.ok ? (
          <p className="mt-2" data-testid="completion-message">Your response has been recorded.</p>
        ) : (
          <ul className="mt-2 text-destructive">
            {done.errors.map((e, i) => <li key={i}>· {e.message}</li>)}
          </ul>
        )}
      </main>
    );
  }

  const visible = questions.filter((q) => {
    if (!q.conditional) return true;
    const actual = answers[q.conditional.depends_on_question_id];
    const expected = q.conditional.expected_value;
    return Array.isArray(actual) ? actual.includes(String(expected)) : String(actual) === String(expected);
  });

  const pages = [...new Set(visible.map((q) => q.page_index))].sort((a, b) => a - b);
  const pageQuestions = visible.filter((q) => q.page_index === pages[page]);
  const isLast = page >= pages.length - 1;

  const setAnswer = (qid: string, v: Answers[string]) => setAnswers((p) => ({ ...p, [qid]: v }));

  const submit = async () => {
    const res = await fetch(`${API_URL}/public/mock-surveys/${id}/submit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answers }),
    });
    const data = await res.json();
    setDone({ ok: data.ok, errors: data.errors ?? [] });
  };

  return (
    <main className="mx-auto max-w-xl p-8">
      <h1 className="text-2xl font-bold">{survey.title}</h1>
      {survey.description && <p className="mt-1 text-muted-foreground">{survey.description}</p>}
      <div className="mt-3 h-1.5 rounded bg-muted">
        <div className="h-1.5 rounded bg-primary" style={{ width: `${((page + 1) / pages.length) * 100}%` }} />
      </div>
      <p className="mt-1 text-xs text-muted-foreground">Page {page + 1} of {pages.length}</p>

      <form onSubmit={(e) => { e.preventDefault(); isLast ? void submit() : setPage(page + 1); }} className="mt-4 space-y-5">
        {pageQuestions.map((q) => (
          <QuestionBlock key={q.id} q={q} answers={answers} setAnswer={setAnswer} />
        ))}
        {isLast ? (
          <button type="submit" data-action="submit"
            className="rounded-md bg-primary px-5 py-2 text-sm text-primary-foreground">
            Submit
          </button>
        ) : (
          <button type="button" data-action="next-page" onClick={() => setPage(page + 1)}
            className="rounded-md bg-primary px-5 py-2 text-sm text-primary-foreground">
            Next
          </button>
        )}
      </form>
    </main>
  );
}

function QuestionBlock({ q, answers, setAnswer }: {
  q: SurveyQuestion;
  answers: Answers;
  setAnswer: (qid: string, v: Answers[string]) => void;
}) {
  const val = answers[q.id];
  const name = q.id;

  const body = () => {
    switch (q.type) {
      case "text":
        return <input type="text" name={name} required={q.required}
          className="w-full rounded border px-3 py-2" value={(val as string) ?? ""}
          onChange={(e) => setAnswer(name, e.target.value)} />;
      case "textarea":
        return <textarea name={name} rows={4} required={q.required}
          className="w-full rounded border px-3 py-2" value={(val as string) ?? ""}
          onChange={(e) => setAnswer(name, e.target.value)} />;
      case "dropdown":
        return (
          <select name={name} required={q.required} className="w-full rounded border px-3 py-2"
            value={(val as string) ?? ""} onChange={(e) => setAnswer(name, e.target.value)}>
            <option value="">—</option>
            {q.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        );
      case "radio":
      case "rating":
      case "likert":
        return (
          <div>
            {q.options.map((o) => (
              <label key={o.value} className="block py-1">
                <input type="radio" name={name} value={o.value} required={q.required}
                  className="mr-2" checked={val === o.value}
                  onChange={() => setAnswer(name, o.value)} />
                {o.label}
              </label>
            ))}
          </div>
        );
      case "checkbox":
      case "multiple_choice":
        return (
          <div>
            {q.options.map((o) => {
              const arr = (val as string[]) ?? [];
              return (
                <label key={o.value} className="block py-1">
                  <input type="checkbox" name={`${name}[]`} value={o.value} className="mr-2"
                    checked={arr.includes(o.value)}
                    onChange={(e) =>
                      setAnswer(name, e.target.checked ? [...arr, o.value] : arr.filter((x) => x !== o.value))
                    } />
                  {o.label}
                </label>
              );
            })}
          </div>
        );
      case "matrix": {
        const matrix = (val as Record<string, string>) ?? {};
        return (
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr>
                <th className="border p-2" />
                {q.options.map((o) => <th key={o.value} className="border p-2">{o.label}</th>)}
              </tr>
            </thead>
            <tbody>
              {q.rows.map((row) => (
                <tr key={row} data-matrix-row={row}>
                  <td className="border p-2">{row}</td>
                  {q.options.map((o) => (
                    <td key={o.value} className="border p-2 text-center">
                      <input type="radio" name={`${name}[${row}]`} value={o.value}
                        checked={matrix[row] === o.value}
                        onChange={() => setAnswer(name, { ...matrix, [row]: o.value })} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        );
      }
      default:
        return null;
    }
  };

  return (
    <fieldset
      className="survey-question rounded-lg border p-4"
      data-question-id={q.id}
      data-question-type={q.type}
      data-question-text={q.text}
      data-required={q.required ? "true" : "false"}
    >
      <legend className="question-text px-1 font-medium">
        {q.text} {q.required && <span className="text-destructive">*</span>}
      </legend>
      {body()}
    </fieldset>
  );
}
