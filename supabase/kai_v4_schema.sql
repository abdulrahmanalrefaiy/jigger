create table if not exists public.kai_memory (
  id uuid primary key default gen_random_uuid(),
  project_slug text not null default 'global',
  category text not null default 'lesson',
  title text not null,
  content text not null,
  updated_at timestamptz not null default now()
);

create table if not exists public.kai_integrations (
  slug text primary key,
  display_name text not null,
  category text not null default 'core',
  status text not null default 'disconnected',
  secret_ref text not null default '',
  last_checked_at timestamptz,
  updated_at timestamptz not null default now()
);

create table if not exists public.kai_files (
  id uuid primary key default gen_random_uuid(),
  project_slug text not null default 'global',
  file_name text not null,
  file_path text not null default '',
  summary text not null default '',
  content text not null default '',
  created_at timestamptz not null default now()
);

alter table public.kai_memory enable row level security;
alter table public.kai_integrations enable row level security;
alter table public.kai_files enable row level security;

insert into public.kai_integrations (slug, display_name, category, status, secret_ref) values
  ('github', 'GitHub', 'dev', 'connected', 'GITHUB_TOKEN'),
  ('cloudflare', 'Cloudflare', 'infra', 'connected', 'CF_API_TOKEN'),
  ('supabase', 'Supabase', 'backend', 'connected', 'SUPABASE_SERVICE_ROLE_KEY'),
  ('groq', 'Groq AI', 'ai', 'connected', 'GROQ_API_KEY'),
  ('gemini', 'Gemini AI', 'ai', 'disconnected', 'GEMINI_API_KEY'),
  ('telegram', 'Telegram', 'comms', 'connected', 'TELEGRAM_BOT_TOKEN'),
  ('youtube', 'YouTube (3 Channels)', 'media', 'connected', 'YOUTUBE_REFRESH_TOKEN'),
  ('pixabay', 'Pixabay', 'media', 'connected', 'PIXABAY_API_KEY'),
  ('oxapay', 'OxaPay', 'billing', 'disconnected', 'OXAPAY_MERCHANT_KEY'),
  ('getly', 'Getly Store', 'store', 'connected', 'GETLY_API_KEY'),
  ('gmail', 'Gmail / Drive', 'comms', 'disconnected', 'GOOGLE_OAUTH_TOKEN'),
  ('ringfoods', 'Ring Foods', 'affiliate', 'connected', '')
on conflict (slug) do nothing;
