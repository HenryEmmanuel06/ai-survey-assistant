# Deployment Guide

## Backend → Render

`render.yaml` at the repo root is a Blueprint. Render → New → Blueprint → select repo.

It provisions three services:

| Service | Type | Root | Notes |
|---------|------|------|-------|
| `ai-survey-backend` | web (Docker) | `backend/` | Health check `/health`; uses `PORT` env |
| `ai-survey-worker` | worker (Docker) | `backend/` | `dockerCommand: python -m app.workers.worker` |
| `ai-survey-redis` | keyvalue | — | Private network; wired via `fromService` |

### Steps

1. Push the repo to GitHub and create the Blueprint.
2. Fill `sync: false` env vars on **both** services:
   `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `OPENAI_API_KEY` (or `GEMINI_API_KEY`).
3. Set on the web service:
   - `CORS_ORIGINS=https://your-app.vercel.app`
   - `FRONTEND_URL=https://your-app.vercel.app` (mock survey take-pages live there)
   - `ALLOWED_AUTOMATION_DOMAINS=your-app.vercel.app,localhost,127.0.0.1`
4. Research automation (set on **both** web and worker — fail-closed without them):
   - `RESEARCH_BASE_URL=https://your-app.vercel.app` (or your approved sandbox)
   - `RESEARCH_ALLOWED_ORIGINS=https://your-app.vercel.app`
   - `RESEARCH_AUTHORIZATION_REFERENCE=<grant/doc reference>`
   - `SESSION_ENCRYPTION_KEY=<Fernet key>` — generate with
     `python -c "from app.research.crypto import generate_key; print(generate_key())"`
   - `AUTOMATION_ENABLED=true` (explicit opt-in)
   - Frontend: `NEXT_PUBLIC_RESEARCH_MODE=true`
5. Deploy. Check `https://<service>.onrender.com/health` and `/docs`.

### Resources & cost

- Playwright image bundles Chromium; the **starter** plan (512MB) can OOM under
  concurrent sessions — use **standard** ($25/mo) for production testing runs, or keep
  `MAX_CONCURRENT_SESSIONS=1` on starter.
- Key-value free tier covers the RQ queue + SSE pub/sub.
- Both services rebuild from the same Dockerfile (~3–5 min builds).

### Local Docker (mirrors prod)

```bash
docker compose up --build          # backend + worker + redis
docker compose run backend pytest  # run tests in the image
```

## Frontend → Vercel

1. Vercel → New Project → import repo → **Root Directory: `frontend`**.
2. Framework: Next.js (auto-detected). Install `npm ci`, build `npm run build`.
3. Environment variables (Production + Preview):

   ```env
   NEXT_PUBLIC_APP_URL=https://your-app.vercel.app
   NEXT_PUBLIC_API_URL=https://your-backend.onrender.com/api/v1
   NEXT_PUBLIC_SUPABASE_URL=https://xxxx.supabase.co
   NEXT_PUBLIC_SUPABASE_ANON_KEY=...
   ```

4. Supabase → Auth → URL Configuration: add `https://your-app.vercel.app` to Site URL
   and `https://your-app.vercel.app/auth/callback` to redirect URLs.
5. Backend `CORS_ORIGINS` must include the Vercel domain (step 3 above).

## Supabase production checklist

- Apply `supabase/migrations/0001_initial_schema.sql` + `seed.sql` on the production project.
- Enable email confirmations + a real SMTP provider.
- Rotate the service-role key if it ever leaves Render env vars.
- To make a user admin: `update profiles set role='admin' where email='you@x.com';`

## CI

`.github/workflows/ci.yml` runs on every push/PR: backend pytest + ruff, frontend
lint/typecheck/build. Playwright browser download is skipped in CI (mock-survey
validation tests don't need Chromium).
