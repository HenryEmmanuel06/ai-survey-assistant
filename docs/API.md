# API Reference

Base URL: `{NEXT_PUBLIC_API_URL}` = `http://localhost:8000/api/v1` (dev)
Interactive docs: `http://localhost:8000/docs` (Swagger UI)

All private endpoints require `Authorization: Bearer <supabase_access_token>`.
Error format: `{ "error": { "code", "message", "detail" } }`.

## Health

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/health` (unversioned) and `/api/v1/health` | none | Liveness |
| GET | `/api/v1/health/ready` | none | Readiness (Redis status) |

## Profiles & settings

| Method | Path | Description |
|--------|------|-------------|
| GET / PATCH | `/profiles/me` | Get/update profile |
| GET / PATCH | `/profiles/me/settings` | Get/update settings (theme, AI provider, budget) |
| GET / PATCH | `/profiles/me/notifications[/{id}]` | List / mark read |
| GET/POST/PATCH/DELETE | `/profiles/me/test-profiles[/{id}]` | Synthetic test personas |

## Studies (manual tracker)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/studies?status=&limit=&offset=` | List |
| POST | `/studies` | Create |
| GET/PATCH/DELETE | `/studies/{id}` | Read/update/delete |

## Earnings

| Method | Path | Description |
|--------|------|-------------|
| GET/POST | `/earnings` | List/create |
| GET | `/earnings/summary` | Daily/weekly/monthly totals |
| GET/PATCH/DELETE | `/earnings/{id}` | Read/update/delete |

## Browser sessions

| Method | Path | Description |
|--------|------|-------------|
| GET | `/sessions` | List |
| GET | `/sessions/{id}` | Detail |
| POST | `/sessions/{id}/terminate` | Terminate active session |

## Automation

| Method | Path | Description |
|--------|------|-------------|
| POST | `/automation/jobs` | Enqueue `{mock_survey_id? \| start_url?, test_profile_id?, use_ai_answers}` (rate-limited) |
| GET | `/automation/jobs` | List |
| GET | `/automation/jobs/{id}` | Detail |
| GET | `/automation/jobs/{id}/logs` | Job logs |
| GET | `/automation/jobs/{id}/events` | **SSE** live updates (accepts `?token=` for EventSource) |
| GET | `/automation/jobs/{id}/report` | Final `TestReport` JSON |
| POST | `/automation/jobs/{id}/pause` `/resume` `/cancel` | Control |

## Mock surveys

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET/POST | `/mock-surveys` | user | List/create (create accepts embedded questions) |
| POST | `/mock-surveys/template` | user | Insert built-in multi-page template |
| GET/PATCH/DELETE | `/mock-surveys/{id}` | user | Detail (with questions)/update/delete |
| POST/DELETE | `/mock-surveys/{id}/questions[/{qid}]` | user | Add/remove question |
| GET | `/mock-surveys/{id}/responses` | user | Submissions incl. validation errors |
| GET | `/public/mock-surveys/{id}` | **none** | Survey + questions for the take page |
| POST | `/public/mock-surveys/{id}/submit` | none (rate-limited) | Validate + store public submission |

## AI

| Method | Path | Description |
|--------|------|-------------|
| POST | `/ai/explain` | Explain a question + ambiguity flags |
| POST | `/ai/classify` | Classify question type |
| POST | `/ai/summarize` | Summarize instructions |
| POST | `/ai/usability` | Usability issues + score |
| GET | `/ai/usage` | Per-call usage logs |
| GET | `/ai/usage/stats` | Monthly totals, per-provider breakdown, budget |

## Stats & domains

| Method | Path | Description |
|--------|------|-------------|
| GET | `/stats/overview` | Dashboard aggregate |
| GET | `/stats/activity` | Activity feed |
| GET | `/domains` | Allowed domains (all users) |
| POST/DELETE | `/domains[/{id}]` | Admin only |

## SSE event shapes

- `event: snapshot` — full job row on connect (reconnection recovery).
- `event: update` — `{job_id, status, current_question_index, current_question,
  progress_percent, message, error_message, report?}`.
