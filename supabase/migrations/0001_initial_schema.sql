-- ============================================================
-- AI Survey Assistant — Initial Schema
-- Supabase PostgreSQL with Row Level Security
-- ============================================================

create extension if not exists "pgcrypto";

-- ---------- Types ----------
create type public.user_role as enum ('user', 'admin');
create type public.study_status as enum ('pending', 'in_progress', 'completed', 'rejected', 'abandoned');
create type public.payment_status as enum ('unpaid', 'pending', 'paid');
create type public.session_status as enum ('starting', 'active', 'paused', 'completed', 'failed', 'terminated');
create type public.job_status as enum ('queued', 'running', 'paused', 'completed', 'failed', 'cancelled');
create type public.ai_provider as enum ('openai', 'gemini');
create type public.survey_question_type as enum (
  'radio', 'checkbox', 'dropdown', 'text', 'textarea',
  'rating', 'likert', 'matrix', 'multiple_choice'
);
create type public.survey_response_status as enum ('in_progress', 'completed', 'validated_failed');

-- ---------- Helper: admin check ----------
-- plpgsql so the body is validated on first call, not at creation —
-- public.profiles is created later in this file.
create or replace function public.is_admin()
returns boolean
language plpgsql
security definer
stable
set search_path = public
as $$
begin
  return exists (
    select 1 from public.profiles
    where id = auth.uid() and role = 'admin'
  );
end;
$$;

-- ---------- profiles ----------
create table public.profiles (
  id          uuid primary key references auth.users (id) on delete cascade,
  email       text not null,
  full_name   text,
  role        public.user_role not null default 'user',
  avatar_url  text,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

-- ---------- user_settings ----------
create table public.user_settings (
  id                   uuid primary key default gen_random_uuid(),
  user_id              uuid not null references public.profiles (id) on delete cascade,
  theme                text not null default 'system' check (theme in ('light', 'dark', 'system')),
  preferred_ai_provider public.ai_provider,
  monthly_ai_budget_usd numeric(10,2) not null default 10.00,
  notifications_enabled boolean not null default true,
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now(),
  unique (user_id)
);

-- ---------- studies ----------
create table public.studies (
  id                        uuid primary key default gen_random_uuid(),
  user_id                   uuid not null references public.profiles (id) on delete cascade,
  name                      text not null,
  platform                  text not null default 'other',
  url                       text,
  researcher_name           text,
  estimated_duration_minutes int check (estimated_duration_minutes is null or estimated_duration_minutes >= 0),
  reward_amount             numeric(10,2) not null default 0 check (reward_amount >= 0),
  currency                  text not null default 'GBP',
  status                    public.study_status not null default 'pending',
  completed_at              timestamptz,
  payment_status            public.payment_status not null default 'unpaid',
  notes                     text,
  created_at                timestamptz not null default now(),
  updated_at                timestamptz not null default now()
);
create index idx_studies_user_status on public.studies (user_id, status);
create index idx_studies_user_completed on public.studies (user_id, completed_at);

-- ---------- earnings ----------
create table public.earnings (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references public.profiles (id) on delete cascade,
  study_id   uuid references public.studies (id) on delete set null,
  amount     numeric(10,2) not null check (amount >= 0),
  currency   text not null default 'GBP',
  source     text not null default 'manual',
  status     public.payment_status not null default 'pending',
  earned_at  timestamptz not null default now(),
  created_at timestamptz not null default now()
);
create index idx_earnings_user_earned_at on public.earnings (user_id, earned_at);

-- ---------- allowed_domains ----------
create table public.allowed_domains (
  id         uuid primary key default gen_random_uuid(),
  domain     text not null unique,
  enabled    boolean not null default true,
  added_by   uuid references public.profiles (id) on delete set null,
  created_at timestamptz not null default now()
);

-- ---------- browser_sessions ----------
create table public.browser_sessions (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references public.profiles (id) on delete cascade,
  status     public.session_status not null default 'starting',
  start_url  text,
  domain     text,
  metadata   jsonb not null default '{}'::jsonb,
  started_at timestamptz not null default now(),
  ended_at   timestamptz,
  created_at timestamptz not null default now()
);
create index idx_browser_sessions_user on public.browser_sessions (user_id, started_at desc);

-- ---------- mock_surveys ----------
create table public.mock_surveys (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references public.profiles (id) on delete cascade,
  title       text not null,
  description text,
  is_template boolean not null default false,
  config      jsonb not null default '{}'::jsonb,  -- {pages, shuffle, show_progress}
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index idx_mock_surveys_user on public.mock_surveys (user_id, created_at desc);

-- ---------- mock_survey_questions ----------
create table public.mock_survey_questions (
  id           uuid primary key default gen_random_uuid(),
  survey_id    uuid not null references public.mock_surveys (id) on delete cascade,
  user_id      uuid not null references public.profiles (id) on delete cascade,
  order_index  int not null,
  page_index   int not null default 0,
  type         public.survey_question_type not null,
  text         text not null,
  required     boolean not null default false,
  options      jsonb not null default '[]'::jsonb,      -- [{label, value}]
  rows         jsonb not null default '[]'::jsonb,      -- matrix rows
  validation   jsonb not null default '{}'::jsonb,      -- {min_length, max_length, min, max, pattern}
  conditional  jsonb,                                    -- {depends_on_question_id, expected_value}
  created_at   timestamptz not null default now(),
  unique (survey_id, order_index)
);
create index idx_msq_survey on public.mock_survey_questions (survey_id, order_index);

-- ---------- test_profiles ----------
create table public.test_profiles (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references public.profiles (id) on delete cascade,
  name         text not null,
  demographics jsonb not null default '{}'::jsonb, -- {age, gender, country, occupation}
  preferences  jsonb not null default '{}'::jsonb,
  created_at   timestamptz not null default now()
);

-- ---------- automation_jobs ----------
create table public.automation_jobs (
  id                     uuid primary key default gen_random_uuid(),
  user_id                uuid not null references public.profiles (id) on delete cascade,
  session_id             uuid references public.browser_sessions (id) on delete set null,
  mock_survey_id         uuid references public.mock_surveys (id) on delete set null,
  test_profile_id        uuid references public.test_profiles (id) on delete set null,
  status                 public.job_status not null default 'queued',
  current_question_index int not null default 0,
  total_questions        int not null default 0,
  progress_percent       numeric(5,2) not null default 0,
  error_message          text,
  report                 jsonb,                     -- final testing report
  started_at             timestamptz,
  finished_at            timestamptz,
  created_at             timestamptz not null default now(),
  updated_at             timestamptz not null default now()
);
create index idx_automation_jobs_user on public.automation_jobs (user_id, created_at desc);
create index idx_automation_jobs_status on public.automation_jobs (status) where status in ('queued', 'running', 'paused');

-- ---------- automation_logs ----------
create table public.automation_logs (
  id         uuid primary key default gen_random_uuid(),
  job_id     uuid not null references public.automation_jobs (id) on delete cascade,
  user_id    uuid not null references public.profiles (id) on delete cascade,
  level      text not null default 'info' check (level in ('debug','info','warning','error')),
  event_type text not null default 'log',
  message    text not null,
  metadata   jsonb not null default '{}'::jsonb, -- e.g. {screenshot_path}
  created_at timestamptz not null default now()
);
create index idx_automation_logs_job on public.automation_logs (job_id, created_at);

-- ---------- mock_survey_responses ----------
create table public.mock_survey_responses (
  id                uuid primary key default gen_random_uuid(),
  survey_id         uuid not null references public.mock_surveys (id) on delete cascade,
  user_id           uuid not null references public.profiles (id) on delete cascade,
  job_id            uuid references public.automation_jobs (id) on delete set null,
  test_profile_id   uuid references public.test_profiles (id) on delete set null,
  answers           jsonb not null default '{}'::jsonb, -- {question_id: answer}
  validation_errors jsonb not null default '[]'::jsonb,
  status            public.survey_response_status not null default 'in_progress',
  completed_at      timestamptz,
  created_at        timestamptz not null default now()
);
create index idx_msr_survey on public.mock_survey_responses (survey_id, created_at desc);

-- ---------- ai_usage_logs ----------
create table public.ai_usage_logs (
  id                uuid primary key default gen_random_uuid(),
  user_id           uuid not null references public.profiles (id) on delete cascade,
  provider          public.ai_provider not null,
  model             text not null,
  operation         text not null,
  prompt_tokens     int not null default 0,
  completion_tokens int not null default 0,
  total_tokens      int not null default 0,
  cost_usd          numeric(10,6) not null default 0,
  latency_ms        int,
  status            text not null default 'ok' check (status in ('ok','error','timeout')),
  created_at        timestamptz not null default now()
);
create index idx_ai_usage_user on public.ai_usage_logs (user_id, created_at desc);

-- ---------- notifications ----------
create table public.notifications (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references public.profiles (id) on delete cascade,
  type       text not null default 'info',
  title      text not null,
  body       text,
  read       boolean not null default false,
  metadata   jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index idx_notifications_user on public.notifications (user_id, read, created_at desc);

-- ---------- updated_at trigger ----------
create or replace function public.set_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end $$;

create trigger trg_profiles_updated      before update on public.profiles         for each row execute function public.set_updated_at();
create trigger trg_user_settings_updated before update on public.user_settings    for each row execute function public.set_updated_at();
create trigger trg_studies_updated       before update on public.studies          for each row execute function public.set_updated_at();
create trigger trg_mock_surveys_updated  before update on public.mock_surveys     for each row execute function public.set_updated_at();
create trigger trg_automation_jobs_upd   before update on public.automation_jobs  for each row execute function public.set_updated_at();

-- ---------- auto-create profile + settings on signup ----------
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (id, email, full_name)
  values (new.id, new.email, coalesce(new.raw_user_meta_data->>'full_name', ''));
  insert into public.user_settings (user_id) values (new.id);
  return new;
end $$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ============================================================
-- Row Level Security
-- ============================================================
alter table public.profiles               enable row level security;
alter table public.user_settings          enable row level security;
alter table public.studies                enable row level security;
alter table public.earnings               enable row level security;
alter table public.allowed_domains        enable row level security;
alter table public.browser_sessions       enable row level security;
alter table public.mock_surveys           enable row level security;
alter table public.mock_survey_questions  enable row level security;
alter table public.mock_survey_responses  enable row level security;
alter table public.test_profiles          enable row level security;
alter table public.automation_jobs        enable row level security;
alter table public.automation_logs        enable row level security;
alter table public.ai_usage_logs          enable row level security;
alter table public.notifications          enable row level security;

-- profiles
create policy "profiles_select_own" on public.profiles for select using (auth.uid() = id or public.is_admin());
create policy "profiles_update_own" on public.profiles for update using (auth.uid() = id) with check (auth.uid() = id);
create policy "profiles_insert_own" on public.profiles for insert with check (auth.uid() = id);

-- generic owner policies
create policy "settings_all_own"   on public.user_settings         for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "studies_all_own"    on public.studies               for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "earnings_all_own"   on public.earnings              for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "sessions_all_own"   on public.browser_sessions      for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "surveys_all_own"    on public.mock_surveys          for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "questions_all_own"  on public.mock_survey_questions for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "responses_all_own"  on public.mock_survey_responses for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "profiles_tp_all"    on public.test_profiles         for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "jobs_all_own"       on public.automation_jobs       for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "logs_all_own"       on public.automation_logs       for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "aiusage_select_own" on public.ai_usage_logs         for select using (auth.uid() = user_id or public.is_admin());
create policy "aiusage_insert_own" on public.ai_usage_logs         for insert with check (auth.uid() = user_id);
create policy "notif_all_own"      on public.notifications         for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- allowed_domains: everyone authenticated can read; only admins can write
create policy "domains_select"      on public.allowed_domains for select using (auth.role() = 'authenticated');
create policy "domains_admin_write" on public.allowed_domains for all   using (public.is_admin()) with check (public.is_admin());
