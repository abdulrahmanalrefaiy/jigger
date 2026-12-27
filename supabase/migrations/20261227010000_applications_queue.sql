-- Research & Applications queue for Kai 9000
-- Stores researched opportunities, troubleshooting findings and
-- ready-to-submit application packets so Abed can review them in one place.
-- Nothing here submits anything: status only moves to 'submitted' after اعتماد.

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
create index if not exists applications_queue_kind_idx
  on public.applications_queue (kind);

alter table public.applications_queue enable row level security;

drop policy if exists "applications service role only" on public.applications_queue;
create policy "applications service role only"
  on public.applications_queue
  for all
  using (auth.role() = 'service_role')
  with check (auth.role() = 'service_role');

create or replace function public.touch_applications_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists applications_touch_updated_at on public.applications_queue;
create trigger applications_touch_updated_at
  before update on public.applications_queue
  for each row
  execute function public.touch_applications_updated_at();

comment on column public.applications_queue.packet is
  'Ready packet: official URL, eligibility check, required documents, drafted answers/bio, pricing terms, risk notes.';
