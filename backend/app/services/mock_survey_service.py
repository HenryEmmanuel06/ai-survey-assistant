"""Mock survey environment: HTML rendering, multi-page serving, validation."""
from __future__ import annotations

import html
import json
import re
from typing import Any
from uuid import UUID

from app.core.errors import NotFoundError


def _esc(v: Any) -> str:
    return html.escape(str(v), quote=True)


def _render_question(q: dict, page_index: int) -> str:
    """Render one question with machine-readable data attributes for automation."""
    if q.get("page_index", 0) != page_index:
        return ""
    qid = _esc(q["id"])
    qtype = q["type"]
    required = "data-required=\"true\"" if q.get("required") else ""
    req_mark = " <span class=\"req\">*</span>" if q.get("required") else ""
    text = _esc(q["text"])
    body = ""

    options = q.get("options") or []
    if qtype in ("radio", "rating", "likert", "multiple_choice") or (qtype == "checkbox" and options):
        tag = "radio" if qtype in ("radio", "rating", "likert") else "checkbox"
        name = qid if tag == "radio" else f"{qid}[]"
        opts = options or [{"label": str(i), "value": str(i)} for i in range(1, 6)]
        body = "".join(
            f'<label class="opt"><input type="{tag}" name="{name}" value="{_esc(o["value"])}"> {_esc(o["label"])}</label>'
            for o in opts
        )
    elif qtype == "checkbox" and not options:
        body = f'<label class="opt"><input type="checkbox" name="{qid}[]" value="yes"> Yes</label>'
    elif qtype == "dropdown":
        opts_html = "".join(f'<option value="{_esc(o["value"])}">{_esc(o["label"])}</option>' for o in options)
        body = f'<select name="{qid}" {"required" if q.get("required") else ""}><option value="">—</option>{opts_html}</select>'
    elif qtype == "textarea":
        body = f'<textarea name="{qid}" rows="4" {"required" if q.get("required") else ""}></textarea>'
    elif qtype == "matrix":
        rows = q.get("rows") or []
        cols = options or [{"label": str(i), "value": str(i)} for i in range(1, 6)]
        head = "".join(f"<th>{_esc(c['label'])}</th>" for c in cols)
        trs = ""
        for r in rows:
            cells = "".join(
                f'<td><input type="radio" name="{qid}[{_esc(r)}]" value="{_esc(c["value"])}"></td>'
                for c in cols
            )
            trs += f'<tr data-matrix-row="{_esc(r)}"><td>{_esc(r)}</td>{cells}</tr>'
        body = f'<table class="matrix"><thead><tr><th></th>{head}</tr></thead><tbody>{trs}</tbody></table>'
    else:  # text
        body = f'<input type="text" name="{qid}" {"required" if q.get("required") else ""}>'

    return (
        f'<fieldset class="survey-question" data-question-id="{qid}" '
        f'data-question-type="{_esc(qtype)}" data-question-text="{text}" {required}>'
        f'<legend class="question-text">{text}{req_mark}</legend>{body}</fieldset>'
    )


def render_survey_page(survey: dict, questions: list[dict], page_index: int,
                       total_pages: int, response_id: str | None = None) -> str:
    """Render a full HTML page for one page of a mock survey."""
    q_html = "".join(_render_question(q, page_index) for q in questions)
    is_last = page_index >= total_pages - 1
    action = f"/mock-survey/{survey['id']}/submit" if is_last else f"/mock-survey/{survey['id']}/page/{page_index + 1}"
    btn = "Submit" if is_last else "Next"
    rid = f'<input type="hidden" name="__response_id" value="{_esc(response_id)}">' if response_id else ""
    progress = int(((page_index + 1) / total_pages) * 100)

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{_esc(survey['title'])}</title>
<style>
 body{{font-family:system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem;color:#1a1a1a}}
 fieldset{{border:1px solid #ddd;border-radius:8px;margin:1rem 0;padding:1rem}}
 legend{{font-weight:600}} .opt{{display:block;margin:.4rem 0}} .req{{color:#c00}}
 .matrix td,.matrix th{{padding:.3rem .6rem;border:1px solid #eee}}
 .bar{{height:6px;background:#eee;border-radius:3px}} .bar>div{{height:6px;background:#2563eb;border-radius:3px}}
 button{{background:#2563eb;color:#fff;border:0;padding:.6rem 1.4rem;border-radius:6px;cursor:pointer}}
 input[type=text],textarea,select{{width:100%;padding:.5rem;border:1px solid #ccc;border-radius:6px}}
</style></head><body>
<h1>{_esc(survey['title'])}</h1>
<p>{_esc(survey.get('description') or '')}</p>
<div class="bar"><div style="width:{progress}%"></div></div>
<p>Page {page_index + 1} of {total_pages}</p>
<form method="POST" action="{action}">{rid}
{q_html}
<button type="submit" data-action="{'submit' if is_last else 'next-page'}">{btn}</button>
</form></body></html>"""


def evaluate_conditionals(questions: list[dict], answers: dict[str, Any]) -> list[dict]:
    """Return only questions whose conditional (if any) is satisfied."""
    visible = []
    for q in questions:
        cond = q.get("conditional")
        if not cond:
            visible.append(q)
            continue
        dep = str(cond.get("depends_on_question_id"))
        expected = cond.get("expected_value")
        actual = answers.get(dep)
        if isinstance(actual, list):
            ok = expected in actual
        else:
            ok = actual == expected or str(actual) == str(expected)
        if ok:
            visible.append(q)
    return visible


def validate_answers(questions: list[dict], answers: dict[str, Any]) -> list[dict]:
    """Validate submitted answers against question rules. Returns error items."""
    errors = []
    visible = evaluate_conditionals(questions, answers)
    for q in visible:
        qid = str(q["id"])
        val = answers.get(qid)
        empty = val is None or val == "" or val == []
        if q.get("required") and empty:
            errors.append({"question_id": qid, "message": "Required question not answered"})
            continue
        if empty:
            continue
        v = q.get("validation") or {}
        if q["type"] in ("text", "textarea"):
            s_val = str(val)
            if v.get("min_length") and len(s_val) < v["min_length"]:
                errors.append({"question_id": qid, "message": f"Below min length {v['min_length']}"})
            if v.get("max_length") and len(s_val) > v["max_length"]:
                errors.append({"question_id": qid, "message": f"Above max length {v['max_length']}"})
            if v.get("pattern") and not re.match(v["pattern"], s_val):
                errors.append({"question_id": qid, "message": "Does not match required format"})
        if q["type"] == "rating":
            try:
                n = float(val)
                if v.get("min") is not None and n < v["min"]:
                    errors.append({"question_id": qid, "message": "Below min rating"})
                if v.get("max") is not None and n > v["max"]:
                    errors.append({"question_id": qid, "message": "Above max rating"})
            except (TypeError, ValueError):
                errors.append({"question_id": qid, "message": "Rating must be numeric"})
        # Option validity for closed questions
        valid_values = {o["value"] for o in (q.get("options") or [])}
        if valid_values and q["type"] in ("radio", "dropdown", "likert", "multiple_choice"):
            if q["type"] == "multiple_choice":
                bad = [a for a in (val if isinstance(val, list) else [val]) if str(a) not in valid_values]
                if bad:
                    errors.append({"question_id": qid, "message": f"Invalid options: {bad}"})
            elif str(val) not in valid_values:
                errors.append({"question_id": qid, "message": "Invalid option"})
    return errors


# ---------------- Template library ----------------

def template_survey(user_id: str) -> dict:
    """A realistic multi-page template covering every supported question type."""
    uid = str(user_id)
    questions = [
        {"order_index": 0, "page_index": 0, "type": "text", "text": "What is your full name?", "required": True,
         "validation": {"min_length": 2, "max_length": 100}},
        {"order_index": 1, "page_index": 0, "type": "radio", "text": "What is your age group?", "required": True,
         "options": [{"label": l, "value": l} for l in ["18-24", "25-34", "35-44", "45-54", "55+"]]},
        {"order_index": 2, "page_index": 0, "type": "dropdown", "text": "Which country do you live in?", "required": True,
         "options": [{"label": l, "value": l} for l in ["United Kingdom", "United States", "Germany", "Other"]]},
        {"order_index": 3, "page_index": 1, "type": "rating", "text": "How satisfied are you with online surveys overall?", "required": True,
         "options": [{"label": str(i), "value": str(i)} for i in range(1, 6)], "validation": {"min": 1, "max": 5}},
        {"order_index": 4, "page_index": 1, "type": "likert", "text": "I find survey questions easy to understand.", "required": False,
         "options": [{"label": l, "value": l} for l in ["Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree"]]},
        {"order_index": 5, "page_index": 1, "type": "multiple_choice", "text": "Which platforms have you used for paid studies?", "required": False,
         "options": [{"label": l, "value": l} for l in ["Prolific", "MTurk", "UserTesting", "Other"]]},
        {"order_index": 6, "page_index": 1, "type": "text", "text": "Which other platform? (optional)", "required": False,
         "conditional": {"expected_value": "Other"}},
        {"order_index": 7, "page_index": 2, "type": "matrix", "text": "Rate the following aspects of your last survey.", "required": True,
         "rows": ["Clarity", "Length", "Payment fairness"],
         "options": [{"label": l, "value": l} for l in ["Poor", "Fair", "Good", "Excellent"]]},
        {"order_index": 8, "page_index": 2, "type": "textarea", "text": "Any other feedback?", "required": False,
         "validation": {"max_length": 1000}},
    ]
    return {
        "user_id": uid,
        "title": "Template: Participant Feedback Survey",
        "description": "Built-in mock survey covering all supported question types.",
        "is_template": True,
        "config": {"pages": 3, "show_progress": True},
        "questions": questions,
    }


def template_question_to_create(q: dict) -> dict:
    """Convert template question dicts to insertable rows (drop runtime helpers)."""
    out = dict(q)
    if out.get("conditional") and "depends_on_question_id" not in out["conditional"]:
        # Placeholder resolved at insert time once ids exist; handled by caller.
        pass
    return out
