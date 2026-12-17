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
