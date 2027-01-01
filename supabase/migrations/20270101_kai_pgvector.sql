-- Enable pgvector extension (free on Supabase)
create extension if not exists vector;

-- Semantic memory vault for Captain Kai across all projects & channels
create table if not exists public.kai_semantic_memory (
  id uuid primary key default gen_random_uuid(),
  project text not null default 'global',
  source text not null default 'chat',
  content text not null,
  embedding vector(768),
  created_at timestamptz not null default now()
);

create index if not exists kai_semantic_memory_embedding_idx
  on public.kai_semantic_memory
  using hnsw (embedding vector_cosine_ops);

-- Fast similarity search RPC callable from kai-brain
create or replace function public.match_kai_memory(
  query_embedding vector(768),
  match_count int default 6,
  filter_project text default null
)
returns table (
  id uuid,
  project text,
  source text,
  content text,
  similarity float
)
language sql stable
as $$
  select
    m.id,
    m.project,
    m.source,
    m.content,
    1 - (m.embedding <=> query_embedding) as similarity
  from public.kai_semantic_memory m
  where m.embedding is not null
    and (filter_project is null or m.project = filter_project)
  order by m.embedding <=> query_embedding
  limit match_count;
$$;
