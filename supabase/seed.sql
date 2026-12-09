-- Seed data: allowed automation domains (local mock environments only).
-- A demo template survey + questions require a real user; create them via the
-- API or dashboard after signing up. These inserts run as the service role.

insert into public.allowed_domains (domain, enabled) values
  ('localhost', true),
  ('127.0.0.1', true)
on conflict (domain) do nothing;
