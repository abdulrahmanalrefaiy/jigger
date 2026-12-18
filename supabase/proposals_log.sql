create table if not exists public.master_plans (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  objective text not null,
  target_audience text not null,
  real_pain text not null,
  monetization text not null,
  mvp_scope text not null,
  status text not null default 'draft',
  priority integer not null default 1,
  submitted_by text not null default 'abed',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.proposals_log (
  id uuid primary key default gen_random_uuid(),
  run_id text,
  plan_id uuid references public.master_plans(id) on delete set null,
  agent_role text not null,
  title text not null,
  hypothesis text not null,
  evidence text not null,
  expected_impact text not null,
  rollback_plan text not null,
  risk_score integer not null check (risk_score between 0 and 100),
  manager_verdict text not null,
  manager_reason text not null,
  need_validated boolean not null default false,
  owner_decision text default 'pending',
  pr_url text,
  created_at timestamptz not null default now()
);

alter table public.master_plans enable row level security;
alter table public.proposals_log enable row level security;

drop policy if exists "admin_all_master_plans" on public.master_plans;
create policy "admin_all_master_plans" on public.master_plans
  for all using (auth.jwt() ->> 'email' in ('abedrefaiy5@gmail.com','abedrefaiy63627@gmail.com'));

drop policy if exists "admin_all_proposals_log" on public.proposals_log;
create policy "admin_all_proposals_log" on public.proposals_log
  for all using (auth.jwt() ->> 'email' in ('abedrefaiy5@gmail.com','abedrefaiy63627@gmail.com'));
