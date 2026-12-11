begin;
create table public.resume_analyses (
 user_id uuid primary key references public.profiles(id) on delete cascade,
 source_sha256 text not null check(length(source_sha256)=64),
 analysis jsonb not null check(jsonb_typeof(analysis)='object'),
 model text not null,
 updated_at timestamptz not null default now()
);
alter table public.resume_analyses enable row level security;
revoke all on public.resume_analyses from anon,authenticated;
grant select,delete on public.resume_analyses to authenticated;
grant all on public.resume_analyses to service_role;
create policy "Read own resume analysis" on public.resume_analyses for select to authenticated using(user_id=auth.uid());
create policy "Delete own resume analysis" on public.resume_analyses for delete to authenticated using(user_id=auth.uid());
commit;
