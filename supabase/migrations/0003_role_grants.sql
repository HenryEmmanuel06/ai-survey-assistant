-- ============================================================================
-- Migration: 0003_role_grants.sql
-- Grant table-level privileges to Supabase API roles.
--
-- RLS policies (0001/0002) control WHICH rows are visible, but PostgreSQL
-- still requires table-level GRANTs for the `authenticated`/`anon` roles or
-- PostgREST returns 42501 "permission denied for table ...".
-- Safe: GRANTs only expose the table; RLS keeps per-user row isolation.
-- ============================================================================

grant usage on schema public to authenticated;
grant usage on schema public to anon;

-- Full table privileges for signed-in users; RLS policies enforce ownership.
grant select, insert, update, delete on all tables in schema public to authenticated;

-- anon only needs SELECT where policies allow it (e.g. nothing user-scoped).
grant select on all tables in schema public to anon;

-- service_role: backend's privileged client; bypasses RLS but still needs
-- table privileges in projects where grants aren't automatic.
grant select, insert, update, delete on all tables in schema public to service_role;

-- Sequences, if any serial/uuid-gen helpers exist.
grant usage on all sequences in schema public to authenticated;
grant usage on all sequences in schema public to anon;
grant usage on all sequences in schema public to service_role;

-- Future tables created by the postgres role (SQL editor / migrations)
-- inherit the same grants automatically.
alter default privileges in schema public
  grant select, insert, update, delete on tables to authenticated;
alter default privileges in schema public
  grant select on tables to anon;
alter default privileges in schema public
  grant select, insert, update, delete on tables to service_role;
