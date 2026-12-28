-- Hardening RLS policies for autonomous brain tables + payment event audit log

alter table public.persona_rules enable row level security;
alter table public.knowledge_vault enable row level security;
alter table public.decision_queue enable row level security;

drop policy if exists "service_role_all_persona_rules" on public.persona_rules;
create policy "service_role_all_persona_rules"
  on public.persona_rules for all to service_role using (true) with check (true);

drop policy if exists "service_role_all_knowledge_vault" on public.knowledge_vault;
create policy "service_role_all_knowledge_vault"
  on public.knowledge_vault for all to service_role using (true) with check (true);

drop policy if exists "service_role_all_decision_queue" on public.decision_queue;
create policy "service_role_all_decision_queue"
  on public.decision_queue for all to service_role using (true) with check (true);

create table if not exists public.payment_events (
  id uuid primary key default gen_random_uuid(),
  provider text not null default 'nowpayments',
  payment_id text not null default '',
  order_id text not null default '',
  status text not null,
  amount numeric,
  currency text not null default 'USD',
  customer_email text not null default '',
  raw_payload jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists payment_events_status_created_at_idx
  on public.payment_events (status, created_at desc);

alter table public.payment_events enable row level security;

drop policy if exists "service_role_all_payment_events" on public.payment_events;
create policy "service_role_all_payment_events"
  on public.payment_events for all to service_role using (true) with check (true);

-- =====================================================================
-- 2026-12-28 — Kai panel repair (appended here on purpose)
-- The deploy workflow applies ONLY this file, so the additive fixes that make
-- the /kai panel and command-center work against the LIVE database live here
-- until CI is allowed to run every migration. Every statement is idempotent.
-- =====================================================================

-- 1) Edge functions reach PostgREST with the service_role key.
grant usage on schema public to service_role;
grant all privileges on all tables in schema public to service_role;
grant all privileges on all sequences in schema public to service_role;
alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;

-- 2) app_integrations — integration tokens, telegram allowlist, per-chat history.
create table if not exists public.app_integrations (
  key text primary key,
  value text not null default '',
  updated_at timestamptz not null default now()
);
alter table public.app_integrations add column if not exists key text;
alter table public.app_integrations add column if not exists value text not null default '';
alter table public.app_integrations add column if not exists updated_at timestamptz not null default now();
do $$
begin
  execute 'create unique index if not exists app_integrations_key_uidx on public.app_integrations (key)';
exception when others then
  raise notice 'app_integrations unique index skipped: %', sqlerrm;
end $$;
alter table public.app_integrations enable row level security;
drop policy if exists "app_integrations service role only" on public.app_integrations;
create policy "app_integrations service role only"
  on public.app_integrations for all to service_role using (true) with check (true);
grant all privileges on public.app_integrations to service_role;

-- 3) persona_rules — bridge the legacy shape (rule_text / active / department)
--    with the panel shape (rule / enabled) so neither reader breaks.
alter table public.persona_rules add column if not exists rule text;
alter table public.persona_rules add column if not exists enabled boolean default true;
alter table public.persona_rules add column if not exists department text default 'general';
alter table public.persona_rules add column if not exists active boolean default true;
alter table public.persona_rules add column if not exists updated_at timestamptz default now();
update public.persona_rules set rule = rule_text
  where coalesce(rule, '') = '' and coalesce(rule_text, '') <> '';
update public.persona_rules set rule_text = rule
  where coalesce(rule_text, '') = '' and coalesce(rule, '') <> '';
update public.persona_rules set enabled = coalesce(active, true) where enabled is null;
update public.persona_rules set active = coalesce(enabled, true) where active is null;
update public.persona_rules set department = 'general' where department is null;
grant all privileges on public.persona_rules to service_role;

-- 4) projects registry (migration 20261227000000 was never applied live).
create table if not exists public.projects (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  slug text unique,
  repo text,
  url text,
  monetization text,
  status text not null default 'active'
    check (status in ('active', 'paused', 'archived')),
  next_milestone text,
  connected_workflows text[] not null default '{}',
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists projects_status_idx on public.projects (status);
create index if not exists projects_repo_idx on public.projects (repo);
alter table public.projects enable row level security;
drop policy if exists "projects service role only" on public.projects;
create policy "projects service role only"
  on public.projects for all to service_role using (true) with check (true);
grant all privileges on public.projects to service_role;

-- 5) applications queue (migration 20261227010000 was never applied live).
create table if not exists public.applications_queue (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  kind text not null default 'opportunity'
    check (kind in ('opportunity', 'application', 'troubleshooting')),
  source_url text,
  checked_at timestamptz,
  eligibility text,
  payout text,
  deadline date,
  risk_notes text,
  packet jsonb not null default '{}'::jsonb,
  status text not null default 'draft'
    check (status in ('draft', 'ready', 'approved', 'submitted', 'rejected', 'archived')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists applications_queue_status_idx
  on public.applications_queue (status, created_at desc);
create index if not exists applications_queue_kind_idx on public.applications_queue (kind);
alter table public.applications_queue enable row level security;
drop policy if exists "applications service role only" on public.applications_queue;
create policy "applications service role only"
  on public.applications_queue for all to service_role using (true) with check (true);
grant all privileges on public.applications_queue to service_role;

-- 6) Remaining tables the panel reads.
grant all privileges on public.decision_queue to service_role;
grant all privileges on public.knowledge_vault to service_role;
grant all privileges on public.production_ledger to service_role;

-- 7) Seed the projects registry so /kai → المشاريع is useful from day one.
insert into public.projects (name, slug, repo, url, monetization, status, next_milestone, connected_workflows, notes)
values
  ('BarMX / JIGGER', 'barmx', 'abdulrahmanalrefaiy/barmx-saas', 'https://barmx.com',
   'اشتراك شهري + عرض تجريبي مجاني', 'active',
   'تثبيت عقد الموقع (/store, /ringfoods, 404) ومراجعة AdSense',
   array['barmx-jigger-reels.yml'],
   'الموقع التجاري. ممنوع أي أسرار أو ملفات أتمتة شخصية داخل هذا المستودع.'),
  ('Getly Zero Capital Store', 'getly-zero-capital', null, 'https://barmx.com/store',
   'عمولة إحالة عبر Getly', 'active', 'قياس نقرات /store أسبوعياً', array[]::text[],
   'يوجَّه عبر redirect من barmx.com/store إلى getly.store.'),
  ('Ring Foods', 'ringfoods', null, 'https://barmx.com/ringfoods',
   'عمولة إحالة', 'active', 'التأكد من استمرار الـ302 بعد كل نشر', array[]::text[],
   'يوجَّه عبر redirect من barmx.com/ringfoods.'),
  ('أثر (Athar)', 'athar', 'abdulrahmanalrefaiy/jigger', 'https://www.youtube.com/@abdulrahmanrefaiy',
   'إعلانات يوتيوب', 'active', 'رفع الصور المصغّرة (ناقص OAuth scope)',
   array['athar-shorts.yml', 'athar-daily-story.yml'], 'قناة القصص العربية اليومية.'),
  ('Refaiy Gaming', 'refaiy-gaming', 'abdulrahmanalrefaiy/jigger', 'https://www.youtube.com/@refaiygaming2027',
   'إعلانات يوتيوب', 'active', 'إصلاح صلاحية الثامبنيل للقناة',
   array['gaming-longform.yml', 'viral-gaming-shorts.yml'], 'فيديوهات غيمينغ طويلة وقصيرة.'),
  ('BarMX / JIGGER YouTube', 'barmx-youtube', 'abdulrahmanalrefaiy/jigger', 'https://www.youtube.com/@barmx-d8r',
   'إعلانات + تحويل لـ barmx.com', 'active', 'مراقبة أول run بعد إصلاح Cloudflare 1010',
   array['barmx-jigger-reels.yml', 'latte-art-shorts.yml'], 'قناة ريلز BarMX ولاتيه آرت.')
on conflict (slug) do nothing;
