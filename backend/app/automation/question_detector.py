"""Detect survey questions on a rendered page and interact with them.

The engine is framework-agnostic: it looks for labelled fieldsets/inputs and
maps them to known question types. Mock surveys rendered by this app annotate
elements with `data-question-id` / `data-question-type` for reliable detection.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DetectedQuestion:
    question_id: str
    type: str
    text: str
    required: bool = False
    options: list[str] = field(default_factory=list)
    rows: list[str] = field(default_factory=list)
    locator_hint: str = ""


DETECT_JS = """
() => {
  const results = [];
  const containers = document.querySelectorAll('[data-question-id], fieldset, .question, .survey-question');
  for (const el of containers) {
    const qid = el.getAttribute('data-question-id') || el.id || ('auto-' + results.length);
    const labelEl = el.querySelector('legend, label.q-text, .question-text, h2, h3, h4');
    const text = (el.getAttribute('data-question-text') || (labelEl ? labelEl.innerText : el.innerText || '')).trim();
    const required = el.getAttribute('data-required') === 'true' || el.querySelector('[required]') !== null;
    const inputs = el.querySelectorAll('input, select, textarea');
    let type = el.getAttribute('data-question-type') || 'unknown';
    const options = [];
    const rows = [];
    if (type === 'unknown') {
      const first = inputs[0];
      if (first) {
        const tag = first.tagName.toLowerCase();
        const itype = (first.getAttribute('type') || '').toLowerCase();
        if (tag === 'select') type = 'dropdown';
        else if (tag === 'textarea') type = 'textarea';
        else if (itype === 'radio') type = 'radio';
        else if (itype === 'checkbox') type = 'checkbox';
        else if (itype === 'range' || el.querySelectorAll('input[type=radio]').length >= 3) type = 'rating';
        else type = 'text';
      } else if (el.querySelector('[data-likert]')) type = 'likert';
      else if (el.querySelector('table')) type = 'matrix';
      else if (inputs.length > 1) type = 'multiple_choice';
    }
    for (const opt of el.querySelectorAll('input[type=radio], input[type=checkbox], select option')) {
      const v = opt.getAttribute('value') || opt.innerText.trim();
      if (v) options.push(v);
    }
    for (const row of el.querySelectorAll('[data-matrix-row]')) {
      rows.push(row.getAttribute('data-matrix-row'));
    }
    if (type !== 'unknown' || inputs.length > 0) {
      results.push({question_id: qid, type, text, required, options, rows});
    }
  }
  return results;
}
"""


async def detect_questions(page) -> list[DetectedQuestion]:  # noqa: ANN001 - playwright Page
    raw: list[dict[str, Any]] = await page.evaluate(DETECT_JS)
    seen: set[str] = set()
    out: list[DetectedQuestion] = []
    for r in raw:
        qid = r["question_id"]
        if qid in seen:
            continue
        seen.add(qid)
        out.append(DetectedQuestion(
            question_id=qid,
            type=r["type"],
            text=r["text"],
            required=bool(r["required"]),
            options=r.get("options") or [],
            rows=r.get("rows") or [],
        ))
    return out


def _container_selector(q: DetectedQuestion) -> str:
    if q.question_id.startswith("auto-"):
        return f'data-question-id="{q.question_id}"'
    return f'[data-question-id="{q.question_id}"], fieldset#{q.question_id}, #{q.question_id}'


async def answer_question(page, q: DetectedQuestion, answer: Any) -> bool:  # noqa: ANN001
    """Fill a single question. Returns True on success."""
    sel = _container_selector(q)
    container = page.locator(sel).first
    if await container.count() == 0:
        return False

    try:
        if q.type in ("text", "textarea"):
            field = container.locator("input[type=text], input:not([type]), textarea").first
            await field.fill(str(answer))
        elif q.type == "dropdown":
            await container.locator("select").first.select_option(label=str(answer))
        elif q.type in ("radio", "rating", "likert"):
            target = container.locator("input[type=radio]")
            n = await target.count()
            chosen = False
            for i in range(n):
                v = await target.nth(i).get_attribute("value")
                if v == str(answer):
                    await target.nth(i).check()
                    chosen = True
                    break
            if not chosen and n:
                # Fallback: numeric rating → click nth
                idx = int(answer) - 1 if str(answer).isdigit() else n // 2
                idx = max(0, min(idx, n - 1))
                await target.nth(idx).check()
        elif q.type in ("checkbox", "multiple_choice"):
            answers = answer if isinstance(answer, list) else [answer]
            boxes = container.locator("input[type=checkbox]")
            n = await boxes.count()
            for i in range(n):
                v = await boxes.nth(i).get_attribute("value")
                if v in [str(a) for a in answers]:
                    await boxes.nth(i).check()
        elif q.type == "matrix":
            if isinstance(answer, dict):
                for row_label, val in answer.items():
                    row = container.locator(f'[data-matrix-row="{row_label}"]').first
                    if await row.count():
                        radios = row.locator("input[type=radio], select")
                        n = await radios.count()
                        for i in range(n):
                            el = radios.nth(i)
                            if await el.get_attribute("value") == str(val):
                                if await el.evaluate("e => e.tagName === 'SELECT'"):
                                    await el.select_option(value=str(val))
                                else:
                                    await el.check()
                                break
        else:
            return False
        return True
    except Exception:
        return False
