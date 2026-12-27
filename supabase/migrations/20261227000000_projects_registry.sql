-- Projects Hub registry for Kai 9000
-- Every project Abed runs is registered here so the dashboard can track
-- repo, domain, monetization, status and the workflows that belong to it.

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
  on public.projects
  for all
  using (auth.role() = 'service_role')
  with check (auth.role() = 'service_role');

create or replace function public.touch_projects_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists projects_touch_updated_at on public.projects;
create trigger projects_touch_updated_at
  before update on public.projects
  for each row
  execute function public.touch_projects_updated_at();

-- Seed the current ecosystem. Safe to re-run.
insert into public.projects (name, slug, repo, url, monetization, status, next_milestone, connected_workflows, notes)
values
  (
    'BarMX / JIGGER',
    'barmx',
    'abdulrahmanalrefaiy/barmx-saas',
    'https://barmx.com',
    'اشتراك شهري + عرض تجريبي مجاني',
    'active',
    'تثبيت عقد الموقع (/store, /ringfoods, 404) ومراجعة AdSense',
    array['barmx-jigger-reels.yml'],
    'الموقع التجاري. ممنوع أي أسرار أو ملفات أتمتة شخصية داخل هذا المستودع.'
  ),
  (
    'Getly Zero Capital Store',
    'getly-zero-capital',
    null,
    'https://barmx.com/store',
    'عمولة إحالة عبر Getly',
    'active',
    'قياس نقرات /store أسبوعياً',
    array[]::text[],
    'يوجَّه عبر redirect من barmx.com/store إلى getly.store.'
  ),
  (
    'Ring Foods',
    'ringfoods',
    null,
    'https://barmx.com/ringfoods',
    'عمولة إحالة',
    'active',
    'التأكد من استمرار الـ302 بعد كل نشر',
    array[]::text[],
    'يوجَّه عبر redirect من barmx.com/ringfoods.'
  ),
  (
    'أثر (Athar)',
    'athar',
    'abdulrahmanalrefaiy/jigger',
    'https://www.youtube.com/@abdulrahmanrefaiy',
    'إعلانات يوتيوب',
    'active',
    'رفع الصور المصغّرة (ناقص OAuth scope)',
    array['athar-shorts.yml', 'athar-daily-story.yml'],
    'قناة القصص العربية اليومية.'
  ),
  (
    'Refaiy Gaming',
    'refaiy-gaming',
    'abdulrahmanalrefaiy/jigger',
    'https://www.youtube.com/@refaiygaming2027',
    'إعلانات يوتيوب',
    'active',
    'إصلاح صلاحية الثامبنيل للقناة',
    array['gaming-longform.yml', 'viral-gaming-shorts.yml'],
    'فيديوهات غيمينغ طويلة وقصيرة.'
  ),
  (
    'BarMX / JIGGER YouTube',
    'barmx-youtube',
    'abdulrahmanalrefaiy/jigger',
    'https://www.youtube.com/@barmx-d8r',
    'إعلانات + تحويل لـ barmx.com',
    'active',
    'مراقبة أول run بعد إصلاح Cloudflare 1010',
    array['barmx-jigger-reels.yml', 'latte-art-shorts.yml'],
    'قناة ريلز BarMX ولاتيه آرت.'
  )
on conflict (slug) do nothing;
