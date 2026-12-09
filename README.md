# AI Survey Assistant

AI-powered survey assistant and automated survey-testing platform. Track studies and
earnings from platforms like Prolific, and run Playwright-based automated QA tests
against **authorized mock survey environments** with AI-generated synthetic answers.

> **Scope & ethics**: the automation engine operates only on explicitly allowlisted
> domains and controlled mock survey environments. It does not bypass CAPTCHAs, evade
> detection, impersonate accounts, or complete paid studies automatically. Real paid
> studies must be completed personally on the original platform.

## Tech stack

| Layer     | Technology |
|-----------|------------|
| Frontend  | Next.js (App Router), TypeScript, Tailwind CSS, shadcn-style UI, TanStack Query, Recharts, Supabase Auth, Lucide icons |
| Backend   | Python 3.12, FastAPI, Pydantic, Uvicorn, Playwright (Chromium), RQ + Redis, OpenAI + Gemini SDKs |
| Database  | Supabase PostgreSQL with Row Level Security |
| Hosting   | Vercel (frontend), Render (backend + worker + key-value) |

## Repository layout

```text
ai-survey-assistant/
├── frontend/            # Next.js app (deploy to Vercel, root dir: frontend)
│   ├── app/             # App Router pages (auth, dashboard, public mock survey)
│   ├── components/      # UI primitives + layout components
│   ├── hooks/           # TanStack Query hooks + SSE hook
│   ├── lib/             # supabase clients, api client, utils
│   ├── services/        # typed API wrappers
│   ├── types/           # shared API types
│   └── middleware.ts    # Supabase session refresh + route protection
├── backend/             # FastAPI app (deploy to Render, root dir: backend)
│   ├── app/
│   │   ├── api/         # versioned REST routers under /api/v1
│   │   ├── core/        # config, logging, auth, errors, rate limiting
│   │   ├── schemas/     # Pydantic request/response models
│   │   ├── services/    # db helpers + mock survey engine
│   │   ├── ai/          # provider-independent AI layer (OpenAI, Gemini)
│   │   ├── automation/  # Playwright engine: domain guard, sessions, detector, runner, events
│   │   ├── workers/     # RQ queue + worker entrypoint
│   │   └── utils/
│   └── tests/           # pytest suite
├── supabase/
│   ├── migrations/      # 0001_initial_schema.sql (14 tables + RLS)
│   └── seed.sql         # allowed_domains seed
├── docs/                # architecture, API, deployment docs
├── render.yaml          # Render blueprint (web + worker + keyvalue)
├── docker-compose.yml   # local dev: backend + worker + redis
└── .github/workflows/   # CI: lint, typecheck, tests, builds
```

## Prerequisites

- Node.js 20+
- Python 3.12
- Docker (optional, for Redis + containerized backend)
- A [Supabase](https://supabase.com) project (free tier works)
- An OpenAI or Gemini API key (optional — heuristic answering works without AI)

## Setup

### 1. Supabase

1. Create a project at supabase.com → copy `Project URL`, `anon key`, `service_role key`.
2. Run the migration in the SQL editor or with the Supabase CLI:

   ```bash
   # Option A: SQL editor — paste supabase/migrations/0001_initial_schema.sql, then supabase/seed.sql
   # Option B: CLI
   supabase link --project-ref <ref>
   supabase db push
   supabase db seed   # or run seed.sql manually
   ```

3. In **Auth → Providers** enable Email. For local dev you may disable "Confirm email"
   or configure SMTP for verification emails.

### 2. Backend

```bash
cd backend
python -m venv venv

# activate:
#   Windows (PowerShell):  .\venv\Scripts\Activate.ps1
#   Windows (cmd):         venv\Scripts\activate.bat
#   macOS/Linux:           source venv/bin/activate

pip install -r requirements.txt
python -m playwright install chromium --with-deps   # --with-deps needs sudo on Linux
cp .env.example .env          # fill in values (see below)
uvicorn app.main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>

### 3. Redis

```bash
# Docker (recommended)
docker compose up -d redis

# Or local install:
#   Windows:  winget install Redis.Redis  (or Memurai)
#   macOS:    brew install redis && brew services start redis
#   Linux:    sudo apt install redis-server
```

Without Redis the API still works — automation jobs run in-process instead of on
the worker (fine for development).

### 4. Worker (background automation)

```bash
cd backend
python -m app.workers.worker
```

### 5. Frontend

```bash
cd frontend
cp .env.example .env.local    # fill in values
npm install
npm run dev                   # http://localhost:3000
```

### Environment variables

Backend (`backend/.env`) — see `backend/.env.example`. Required:

```env
SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_ANON_KEY=...
SUPABASE_SERVICE_ROLE_KEY=...
SECRET_KEY=                     # optional: legacy HS256 tokens during key rotation — see JWT section
CORS_ORIGINS=http://localhost:3000
REDIS_URL=redis://localhost:6379/0
AI_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

Frontend (`frontend/.env.local`) — see `frontend/.env.example`:

```env
NEXT_PUBLIC_SUPABASE_URL=https://xxxx.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=...
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

**Never commit real credentials.** `.env*` files are gitignored; only `.env.example` is tracked.

## Quick start flow

1. Register → dashboard at `/dashboard`.
2. Settings → create a synthetic test profile (persona).
3. Survey Testing → "Create template survey" → "Run test". Watch live progress via SSE.
4. Study Tracker → record real studies manually; Earnings Tracker → analytics.

## Research automation (Phase 2)

Authorized research survey automation extends the platform with research accounts,
survey discovery, filtering, synthetic profiles, an automation control center, live
browser monitoring, and exportable analytics.

### New database objects

`supabase/migrations/0002_research_automation.sql` adds 12 tables: `research_accounts`,
`research_authorizations`, `approved_studies`, `survey_discoveries`, `survey_filters`,
`synthetic_profiles`, `automation_sessions`, `survey_test_results`,
`question_test_results`, `browser_events`, `skipped_surveys`, `research_audit_logs` —
all UUID-keyed, indexed, and protected by per-user RLS. Apply it after `0001`.

### Required configuration

Research automation **fails closed**: API calls return 503 until every required
variable is set in `backend/.env`:

```env
RESEARCH_MODE=true
RESEARCH_ENVIRONMENT=sandbox
RESEARCH_BASE_URL=http://localhost:3000            # approved environment (or frontend URL for the simulator)
RESEARCH_ALLOWED_ORIGINS=http://localhost:3000      # comma-separated approved origins
RESEARCH_AUTHORIZATION_REFERENCE=grant-2026-001     # your authorization document reference
AUTOMATION_ENABLED=true                           # explicit opt-in required
SESSION_ENCRYPTION_KEY=                           # python -c "from app.research.crypto import generate_key; print(generate_key())"
REQUIRE_APPROVED_STUDY_ID=true
REQUIRE_HUMAN_REVIEW=true
```

### Research setup flow

1. **Apply migrations** — run `0002_research_automation.sql` in Supabase.
2. **Generate the encryption key** (`backend/`):
   `python -c "from app.research.crypto import generate_key; print(generate_key())"`
   → set `SESSION_ENCRYPTION_KEY`.
3. **Research Accounts** page → add an account → record authorization scope
   (reference, allowed origins, approved study IDs) → Connect with the
   environment-issued token. Tokens are Fernet-encrypted server-side; only
   ciphertext is stored and plaintext is never returned.
4. **Approved studies** — add study identifiers; anything outside the list is rejected.
5. **Synthetic Profiles** page → create personas for consistent test responses.
6. **Discovery & Filters** page → configure exclusions (camera, mic, uploads,
   identity, duration, question types, daily caps) → "Run discovery".
7. **Automation Center** → pick account + profile + mode (manual review pauses
   before each survey) → Start. Monitor live URL, screenshots, navigation
   history, question progress, and AI usage. Pause / Resume / Stop / Emergency
   stop are immediate.
8. **Research Analytics** → metrics + skip reasons + CSV/JSON export.

### Discovery connector and the documented blocker

A public Prolific participant/test-account API does **not** exist. The discovery
connector (`backend/app/research/discovery.py`) has two paths:

- `RESEARCH_BASE_URL` set → calls `{base}/api/v1/surveys` — the sanctioned
  environment contract. Swap in your approved environment's real endpoint when
  one is provided.
- Otherwise → **internal simulator fallback**: your mock surveys become
  discoveries targeting the public take page, exercising the full pipeline end
  to end without external systems.

### Scope enforcement

- Origins must match `RESEARCH_ALLOWED_ORIGINS` or an account authorization's
  `allowed_origins` — re-verified after every navigation (redirects included);
  violations are logged as `origin_violation` browser events and the survey is skipped.
- `REQUIRE_APPROVED_STUDY_ID=true` (default) rejects surveys whose external ID is
  not in `approved_studies`.
- Surveys whose requirements can't be determined confidently pause the session
  for administrator review rather than proceeding.
- Worker dedup: a session only runs while its status is `queued`, so restarts
  cannot double-submit.
- No CAPTCHA bypass, identity-verification bypass, anti-detection, or
  participation in live paid studies — `ALLOW_LIVE_PAID_STUDIES` defaults to false.

## Testing

```bash
# Backend (no external services required)
cd backend && pytest -v

# Frontend typecheck + lint
cd frontend && npm run typecheck && npm run lint
```

## Deployment

- **Frontend → Vercel**: import repo, root dir `frontend`, framework Next.js. See `docs/DEPLOYMENT.md`.
- **Backend → Render**: `render.yaml` blueprint provisions web + worker + Redis-compatible key-value. See `docs/DEPLOYMENT.md`.
- Set `FRONTEND_URL` and `CORS_ORIGINS` on the backend to your Vercel domain.

## Security model

- Supabase JWT verification on every private endpoint: asymmetric tokens
  (ES256/RS256/EdDSA) verify against `{SUPABASE_URL}/auth/v1/.well-known/jwks.json`
  with signature, expiry, issuer and audience enforced, a 1-hour JWKS cache, and a
  one-time refresh on unknown `kid` for signing-key rotation. Legacy HS256 tokens
  verify against `SECRET_KEY` when set, else delegate to `/auth/v1/user`.
  `SUPABASE_JWT_AUDIENCE`/`SUPABASE_JWT_ISSUER` override defaults if needed.
- All user tables have RLS policies; the service-role key is only used server-side with explicit `user_id` scoping.
- Domain allowlist enforced at the network layer (Playwright route interception) — redirects included.
- Per-user AI spend limits, token accounting in `ai_usage_logs`, rate limiting via slowapi.

See `docs/ARCHITECTURE.md` for the full design and `docs/API.md` for endpoint reference.
