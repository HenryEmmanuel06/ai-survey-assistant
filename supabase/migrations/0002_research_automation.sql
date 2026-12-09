-- 0002_research_automation.sql
-- Phase 2: authorized research survey automation tables.
-- Conventions: UUID PKs, timestamptz, user-scoped RLS, updated_at triggers reuse
-- set_updated_at() from 0001.

create type research_account_status as enum ('disconnected', 'connecting', 'connected', 'expired', 'error');
create type research_session_status as enum ('idle', 'queued', 'running', 'paused', 'stopped', 'emergency_stopped', 'completed', 'failed');
create type research_execution_mode as enum ('manual_review', 'autonomous');
create type survey_test_status as enum ('pending', 'in_progress', 'completed', 'failed', 'skipped', 'validation_failed');
create type question_validation_status as enum ('pending', 'answered', 'validated', 'validation_failed', 'skipped');

-- ---------------------------------------------------------------------------
-- research_accounts: authorized test accounts. Only encrypted credential
-- material is stored (never plaintext, never returned to the frontend).
-- ---------------------------------------------------------------------------
create table research_accounts (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    label text not null,
    environment text not null default 'sandbox',        -- e.g. sandbox, staging
    base_url text,                                       -- approved environment URL
    status research_account_status not null default 'disconnected',
    credentials_encrypted text,                          -- Fernet ciphertext only
    session_expires_at timestamptz,
    connected_at timestamptz,
    last_error text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index idx_research_accounts_user on research_accounts(user_id);

-- ---------------------------------------------------------------------------
-- research_authorizations: recorded scope of research authorization per account
-- ---------------------------------------------------------------------------
create table research_authorizations (
    id uuid primary key default gen_random_uuid(),
    account_id uuid not null references research_accounts(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    reference text not null,                            -- authorization document/grant reference
    scope_description text not null,
    allowed_origins text[] not null default '{}',
    approved_study_ids text[] not null default '{}',
    granted_at timestamptz not null default now(),
    expires_at timestamptz,
    created_at timestamptz not null default now()
);
create index idx_research_authorizations_account on research_authorizations(account_id);
create index idx_research_authorizations_user on research_authorizations(user_id);

-- ---------------------------------------------------------------------------
-- approved_studies: explicit allowlist of study identifiers within scope
-- ---------------------------------------------------------------------------
create table approved_studies (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    account_id uuid references research_accounts(id) on delete cascade,
    study_identifier text not null,
    name text not null,
    enabled boolean not null default true,
    notes text,
    created_at timestamptz not null default now(),
    unique (user_id, study_identifier)
);
create index idx_approved_studies_user on approved_studies(user_id);

-- ---------------------------------------------------------------------------
-- survey_discoveries: metadata extracted about available test surveys
-- ---------------------------------------------------------------------------
create table survey_discoveries (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    account_id uuid references research_accounts(id) on delete set null,
    external_id text not null,                          -- survey identifier in the environment
    title text not null,
    description text,
    url text not null,
    estimated_duration_minutes int,
    device_requirements jsonb not null default '{}',
    requires_camera boolean not null default false,
    requires_microphone boolean not null default false,
    requires_audio_recording boolean not null default false,
    requires_video_recording boolean not null default false,
    requires_file_upload boolean not null default false,
    requires_external_software boolean not null default false,
    requires_identity boolean not null default false,
    question_categories text[] not null default '{}',
    eligibility text not null default 'unknown' check (eligibility in ('eligible','ineligible','unknown','review')),
    eligibility_confidence real not null default 0,
    metadata jsonb not null default '{}',               -- e.g. mock_survey_id link
    discovered_at timestamptz not null default now(),
    created_at timestamptz not null default now()
);
create index idx_survey_discoveries_user on survey_discoveries(user_id);
create index idx_survey_discoveries_eligible on survey_discoveries(eligibility);

-- ---------------------------------------------------------------------------
-- survey_filters: one configurable filter set per user
-- ---------------------------------------------------------------------------
create table survey_filters (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade unique,
    skip_camera boolean not null default true,
    skip_microphone boolean not null default true,
    skip_audio_recording boolean not null default true,
    skip_video_recording boolean not null default true,
    skip_file_uploads boolean not null default true,
    skip_external_software boolean not null default true,
    skip_identity_verification boolean not null default true,
    max_survey_duration_minutes int not null default 30,
    supported_question_types text[] not null default
        '{radio,checkbox,multiple_choice,dropdown,text,textarea,rating,likert,matrix}',
    max_sessions_per_day int not null default 10,
    min_ai_confidence real not null default 0.90,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- synthetic_profiles: research personas (richer than test_profiles)
-- ---------------------------------------------------------------------------
create table synthetic_profiles (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    name text not null,
    age_range text,                                     -- e.g. "25-34"
    country text,
    occupation text,
    education text,
    employment_status text,
    interests text[] not null default '{}',
    household jsonb not null default '{}',              -- size, children, income_band
    tech_usage jsonb not null default '{}',             -- devices, os, browser
    attributes jsonb not null default '{}',             -- research-specific extras
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index idx_synthetic_profiles_user on synthetic_profiles(user_id);

-- ---------------------------------------------------------------------------
-- automation_sessions: orchestrated testing runs against discovered surveys
-- ---------------------------------------------------------------------------
create table automation_sessions (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    account_id uuid references research_accounts(id) on delete set null,
    synthetic_profile_id uuid references synthetic_profiles(id) on delete set null,
    status research_session_status not null default 'queued',
    mode research_execution_mode not null default 'manual_review',
    current_url text,
    current_survey_id uuid,
    current_question text,
    questions_processed int not null default 0,
    surveys_completed int not null default 0,
    surveys_skipped int not null default 0,
    surveys_failed int not null default 0,
    ai_tokens_used int not null default 0,
    ai_cost_usd numeric(10,6) not null default 0,
    human_interventions int not null default 0,
    emergency_stop boolean not null default false,
    error_message text,
    started_at timestamptz,
    ended_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index idx_automation_sessions_user on automation_sessions(user_id);
create index idx_automation_sessions_status on automation_sessions(status);

-- ---------------------------------------------------------------------------
-- survey_test_results: outcome per discovered survey within a session
-- ---------------------------------------------------------------------------
create table survey_test_results (
    id uuid primary key default gen_random_uuid(),
    session_id uuid not null references automation_sessions(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    discovery_id uuid references survey_discoveries(id) on delete set null,
    status survey_test_status not null default 'pending',
    answers jsonb not null default '{}',
    validation_report jsonb not null default '{}',
    synthetic_answers_flag boolean not null default true,  -- marks synthetic responses in reports
    duration_seconds real,
    error_message text,
    started_at timestamptz,
    finished_at timestamptz,
    created_at timestamptz not null default now()
);
create index idx_survey_test_results_session on survey_test_results(session_id);
create index idx_survey_test_results_status on survey_test_results(status);

-- ---------------------------------------------------------------------------
-- question_test_results: per-question structured outcomes
-- ---------------------------------------------------------------------------
create table question_test_results (
    id uuid primary key default gen_random_uuid(),
    survey_test_result_id uuid not null references survey_test_results(id) on delete cascade,
    session_id uuid not null references automation_sessions(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    question_identifier text not null,
    question_text text,
    question_type text not null,
    available_options jsonb not null default '[]',
    synthetic_response jsonb,
    confidence real,
    validation_status question_validation_status not null default 'pending',
    page_index int not null default 0,
    detail jsonb not null default '{}',
    created_at timestamptz not null default now()
);
create index idx_question_test_results_result on question_test_results(survey_test_result_id);
create index idx_question_test_results_session on question_test_results(session_id);

-- ---------------------------------------------------------------------------
-- browser_events: navigation/action/error trail per session
-- ---------------------------------------------------------------------------
create table browser_events (
    id uuid primary key default gen_random_uuid(),
    session_id uuid not null references automation_sessions(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    event_type text not null,                           -- navigation, action, error, screenshot, origin_violation
    url text,
    action text,
    message text,
    screenshot_path text,
    detail jsonb not null default '{}',
    created_at timestamptz not null default now()
);
create index idx_browser_events_session on browser_events(session_id);
create index idx_browser_events_type on browser_events(event_type);

-- ---------------------------------------------------------------------------
-- skipped_surveys: surveys excluded by filters or eligibility
-- ---------------------------------------------------------------------------
create table skipped_surveys (
    id uuid primary key default gen_random_uuid(),
    session_id uuid not null references automation_sessions(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    discovery_id uuid references survey_discoveries(id) on delete set null,
    reason text not null,
    detail jsonb not null default '{}',
    created_at timestamptz not null default now()
);
create index idx_skipped_surveys_session on skipped_surveys(session_id);

-- ---------------------------------------------------------------------------
-- research_audit_logs: immutable trail of research-relevant actions
-- ---------------------------------------------------------------------------
create table research_audit_logs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    action text not null,                               -- account.connect, session.start, ...
    resource_type text,
    resource_id uuid,
    metadata jsonb not null default '{}',
    created_at timestamptz not null default now()
);
create index idx_research_audit_logs_user on research_audit_logs(user_id);
create index idx_research_audit_logs_action on research_audit_logs(action);

-- ---------------------------------------------------------------------------
-- updated_at triggers (reuse set_updated_at from 0001)
-- ---------------------------------------------------------------------------
create trigger trg_research_accounts_updated before update on research_accounts
    for each row execute function set_updated_at();
create trigger trg_survey_filters_updated before update on survey_filters
    for each row execute function set_updated_at();
create trigger trg_synthetic_profiles_updated before update on synthetic_profiles
    for each row execute function set_updated_at();
create trigger trg_automation_sessions_updated before update on automation_sessions
    for each row execute function set_updated_at();

-- ---------------------------------------------------------------------------
-- Row Level Security: all research tables are strictly user-owned
-- ---------------------------------------------------------------------------
alter table research_accounts enable row level security;
alter table research_authorizations enable row level security;
alter table approved_studies enable row level security;
alter table survey_discoveries enable row level security;
alter table survey_filters enable row level security;
alter table synthetic_profiles enable row level security;
alter table automation_sessions enable row level security;
alter table survey_test_results enable row level security;
alter table question_test_results enable row level security;
alter table browser_events enable row level security;
alter table skipped_surveys enable row level security;
alter table research_audit_logs enable row level security;

create policy "research_accounts_owner" on research_accounts
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "research_authorizations_owner" on research_authorizations
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "approved_studies_owner" on approved_studies
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "survey_discoveries_owner" on survey_discoveries
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "survey_filters_owner" on survey_filters
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "synthetic_profiles_owner" on synthetic_profiles
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "automation_sessions_owner" on automation_sessions
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "survey_test_results_owner" on survey_test_results
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "question_test_results_owner" on question_test_results
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "browser_events_owner" on browser_events
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "skipped_surveys_owner" on skipped_surveys
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "research_audit_logs_owner" on research_audit_logs
    for select using (user_id = auth.uid());   -- read-only; inserts via service role
