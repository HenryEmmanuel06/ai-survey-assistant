# Architecture

## System overview

```
┌────────────┐   HTTPS    ┌──────────────┐   REST /api/v1   ┌─────────────────┐
│  Browser   │◄──────────►│   Next.js    │◄────────────────►│   FastAPI       │
│  (React)   │            │   (Vercel)   │   Bearer JWT     │   (Render web)  │
└────────────┘            └──────────────┘                  └────────┬────────┘
      │                    │ Supabase JS                            │
      │                    ▼                                        ▼
      │              Supabase Auth ◄──────── verify JWT ────── core/security.py
      │                                                           │
      │            public take-page                    enqueue    ▼
      │            /mock-survey/:id/take            ┌────────► Redis/RQ ◄────────┐
      │                    ▲                        │            │               │
      │                    │ Playwright Chromium    │            ▼               │
      │                    └────────────────────────│   worker (Render worker)   │
      │                                             │     automation/runner.py   │
      ▼                                             │            │               │
   Supabase Postgres (RLS) ◄──── service role ──────┴────────────┘               │
                                                                                │
   SSE: /automation/jobs/:id/events  ◄── bus.publish (local + Redis pub/sub) ◄───┘
```

## Request flow

1. **Auth**: Supabase issues a JWT on login. The frontend stores it in cookies
   (`@supabase/ssr`). `middleware.ts` refreshes sessions and guards `/dashboard/*`.
2. **API calls**: `services/api.ts` attaches `Authorization: Bearer <token>`; the
   backend verifies it in `core/security.py` (JWKS for ES256, JWT secret for HS256,
   `/auth/v1/user` as a final fallback).
3. **Data access**: `db_helpers.py` always filters `user_id = auth.uid()`. Queries run
   through the anon client with the user JWT so Postgres RLS also applies; the service
   client is used only where the backend already enforces ownership.
4. **Automation**: `POST /automation/jobs` validates the target URL against the
   allowlist, inserts a job row, and enqueues `run_automation_job_sync` on RQ. The
   worker launches Chromium, intercepts every request through `DomainGuard.attach`
   (aborts disallowed hosts, including redirects), detects questions via
   `question_detector.py`, answers them (AI or heuristic), pages through the survey,
   submits, captures screenshots, and writes a `TestReport` JSON on the job.
5. **Live updates**: the runner publishes events on the `EventBus` (in-process queues
   + Redis pub/sub channel `job-events:<id>`). `GET /automation/jobs/:id/events`
   streams them via SSE; the frontend `useJobEvents` hook handles reconnects and shows
   progress, current question, and the final report.
6. **Pause/resume/cancel**: the API flips `automation_jobs.status`; the runner polls
   the row in `check_control()` — sleeps while `paused`, aborts on `cancelled`.

## AI layer

`app/ai/base.py` defines `AIProvider.structured()` returning a Pydantic-validated
`AIResult` (data + token usage + cost + latency). `engine.py` selects the provider
(`AI_PROVIDER`), enforces the per-user monthly budget, retries with exponential
backoff, and logs every call to `ai_usage_logs`. All model responses are validated
with Pydantic — malformed JSON fails the call and counts toward `status='error'`.

## Security boundaries

- **Domain allowlist**: union of `ALLOWED_AUTOMATION_DOMAINS` env var and enabled
  `allowed_domains` rows (admin-managed). Checked before navigation AND per-request
  via route interception.
- **No stealth**: no CAPTCHA bypass, fingerprint spoofing, or third-party automation.
- **Secrets**: only `NEXT_PUBLIC_*` vars reach the browser; service-role key never
  leaves the backend.

## Scaling notes

- `MAX_CONCURRENT_SESSIONS` bounds Chromium concurrency per worker process; scale the
  Render worker replica count for more parallelism.
- Render starter (512MB) is tight for Chromium — use standard plan (2GB) for reliable
  headless runs. Key-value free tier suffices for the queue.
