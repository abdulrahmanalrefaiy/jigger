create table if not exists public.arcade_games (
  id uuid primary key default gen_random_uuid(),
  slug text unique not null,
  owner_id uuid not null references auth.users(id) on delete cascade,
  title text not null,
  prompt text not null,
  html_code text not null,
  status text not null default 'unlisted' check (status in ('unlisted','published','blocked')),
  plays integer not null default 0,
  created_at timestamptz not null default now()
);

create index if not exists idx_arcade_games_owner_time on public.arcade_games (owner_id, created_at desc);
create index if not exists idx_arcade_games_status_plays on public.arcade_games (status, plays desc);

alter table public.arcade_games enable row level security;

drop policy if exists "arcade_read_public" on public.arcade_games;
create policy "arcade_read_public" on public.arcade_games
  for select using (status in ('unlisted','published') or auth.uid() = owner_id);

drop policy if exists "arcade_insert_own" on public.arcade_games;
create policy "arcade_insert_own" on public.arcade_games
  for insert with check (auth.uid() = owner_id);

drop policy if exists "arcade_update_own" on public.arcade_games;
create policy "arcade_update_own" on public.arcade_games
  for update using (auth.uid() = owner_id) with check (auth.uid() = owner_id);

drop policy if exists "arcade_delete_own" on public.arcade_games;
create policy "arcade_delete_own" on public.arcade_games
  for delete using (auth.uid() = owner_id);

create or replace function public.increment_arcade_plays(game_slug text)
returns void
language sql
security definer
as $$
  update public.arcade_games
  set plays = plays + 1
  where slug = game_slug and status in ('unlisted','published');
$$;

grant select on public.arcade_games to anon, authenticated;
grant insert, update, delete on public.arcade_games to authenticated;
grant execute on function public.increment_arcade_plays(text) to anon, authenticated;
