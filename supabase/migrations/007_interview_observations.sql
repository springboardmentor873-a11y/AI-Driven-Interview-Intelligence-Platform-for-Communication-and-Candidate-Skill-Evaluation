begin;
create table public.interview_observations (
 session_id uuid not null references public.interview_sessions(id) on delete cascade,
 question_index integer not null check(question_index between 0 and 4),
 answer_snapshot text not null check(char_length(answer_snapshot) between 1 and 4000),
 observations jsonb not null check(jsonb_typeof(observations)='object' and octet_length(observations::text)<20000),
 primary key(session_id,question_index)
);
alter table public.interview_observations enable row level security;
revoke all on public.interview_observations from anon,authenticated;
grant select,insert,update,delete on public.interview_observations to authenticated;
grant all on public.interview_observations to service_role;
create policy "Read visible session observations" on public.interview_observations for select to authenticated
using(exists(select 1 from public.interview_sessions s where s.id=session_id));
create policy "Owner adds observations" on public.interview_observations for insert to authenticated
with check(exists(select 1 from public.interview_sessions s where s.id=session_id and s.user_id=auth.uid() and s.status='in_progress'));
create policy "Owner updates observations" on public.interview_observations for update to authenticated
using(exists(select 1 from public.interview_sessions s where s.id=session_id and s.user_id=auth.uid() and s.status='in_progress'))
with check(exists(select 1 from public.interview_sessions s where s.id=session_id and s.user_id=auth.uid() and s.status='in_progress'));
create policy "Owner removes observations" on public.interview_observations for delete to authenticated
using(exists(select 1 from public.interview_sessions s where s.id=session_id and s.user_id=auth.uid() and s.status='in_progress'));
commit;
