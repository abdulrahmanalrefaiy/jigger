create table if not exists public.persona_rules (
  id uuid primary key default gen_random_uuid(),
  rule text not null,
  enabled boolean not null default true,
  source text not null default 'user',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.knowledge_vault (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  content text not null,
  category text not null default 'general',
  created_at timestamptz not null default now()
);

create table if not exists public.decision_queue (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  description text not null,
  rationale text not null default '',
  priority text not null default 'normal' check (priority in ('low', 'normal', 'high')),
  status text not null default 'pending' check (status in ('pending', 'approved', 'rejected', 'modified')),
  source text not null default 'autonomous_cycle',
  resolution_note text not null default '',
  created_at timestamptz not null default now(),
  resolved_at timestamptz
);

create index if not exists decision_queue_status_created_at_idx
  on public.decision_queue (status, created_at desc);

alter table public.persona_rules enable row level security;
alter table public.knowledge_vault enable row level security;
alter table public.decision_queue enable row level security;
