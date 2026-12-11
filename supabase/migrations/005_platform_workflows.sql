begin;
-- Helpers execute as table owner to avoid recursive profile policies.
create function public.is_platform_admin() returns boolean language sql stable security definer set search_path = '' as $$
select exists(select 1 from public.profiles where id = auth.uid() and role = 'admin'); $$;
revoke all on function public.is_platform_admin() from public;
grant execute on function public.is_platform_admin() to authenticated;

create table public.evaluator_assignments (
 candidate_id uuid not null references public.profiles(id) on delete cascade,
 evaluator_id uuid not null references public.profiles(id) on delete cascade,
 created_at timestamptz not null default now(), primary key(candidate_id,evaluator_id)
);
alter table public.evaluator_assignments enable row level security;
revoke all on public.evaluator_assignments from anon, authenticated;
grant select on public.evaluator_assignments to authenticated;
create policy "See own assignments" on public.evaluator_assignments for select to authenticated
using (candidate_id=auth.uid() or evaluator_id=auth.uid() or public.is_platform_admin());
create function public.can_review(candidate uuid) returns boolean language sql stable security definer set search_path = '' as $$
select public.is_platform_admin() or exists(select 1 from public.evaluator_assignments a join public.profiles p on p.id=a.evaluator_id where a.candidate_id=candidate and a.evaluator_id=auth.uid() and p.role='recruiter'); $$;
revoke all on function public.can_review(uuid) from public;
grant execute on function public.can_review(uuid) to authenticated;
create policy "Review assigned sessions" on public.interview_sessions for select to authenticated using(public.can_review(user_id));
-- Do not expose candidate contact/profile details to evaluators. Sessions use IDs.
create policy "Admin reads profiles" on public.profiles for select to authenticated using(public.is_platform_admin());

create table public.interview_reports (
 id uuid primary key default gen_random_uuid(),
 session_id uuid not null unique references public.interview_sessions(id) on delete cascade,
 user_id uuid not null references public.profiles(id) on delete cascade,
 report jsonb not null, score numeric not null check(score between 0 and 100),
 created_at timestamptz not null default now()
);
alter table public.interview_reports enable row level security;
revoke all on public.interview_reports from anon, authenticated;
grant select on public.interview_reports to authenticated;
create policy "Read own or assigned reports" on public.interview_reports for select to authenticated
using(user_id=auth.uid() or public.can_review(user_id));

create table public.evaluator_reviews (
 session_id uuid not null references public.interview_sessions(id) on delete cascade,
 evaluator_id uuid not null references public.profiles(id) on delete cascade,
 notes text not null check(char_length(notes) between 1 and 4000),
 created_at timestamptz not null default now(), primary key(session_id,evaluator_id)
);
alter table public.evaluator_reviews enable row level security;
revoke all on public.evaluator_reviews from anon, authenticated;
grant select,insert,update on public.evaluator_reviews to authenticated;
create policy "Read session reviews" on public.evaluator_reviews for select to authenticated using(exists(select 1 from public.interview_sessions s where s.id=session_id));
create policy "Assigned evaluators write reviews" on public.evaluator_reviews for insert to authenticated with check(evaluator_id=auth.uid() and exists(select 1 from public.interview_sessions s where s.id=session_id and public.can_review(s.user_id)));
create policy "Assigned evaluators edit reviews" on public.evaluator_reviews for update to authenticated using(evaluator_id=auth.uid() and exists(select 1 from public.interview_sessions s where s.id=session_id and public.can_review(s.user_id))) with check(evaluator_id=auth.uid() and exists(select 1 from public.interview_sessions s where s.id=session_id and public.can_review(s.user_id)));

create table public.interview_templates (
 id uuid primary key default gen_random_uuid(), owner_id uuid not null references public.profiles(id),
 title text not null check(char_length(title) between 2 and 100),
 questions text[] not null check(cardinality(questions)=5 and octet_length(array_to_string(questions,''))<=30000),
 created_at timestamptz not null default now()
);
alter table public.interview_templates enable row level security;
revoke all on public.interview_templates from anon, authenticated;
grant select,insert,delete on public.interview_templates to authenticated;
create policy "Read own or assigned templates" on public.interview_templates for select to authenticated using(owner_id=auth.uid() or public.is_platform_admin() or exists(select 1 from public.evaluator_assignments a where a.evaluator_id=owner_id and a.candidate_id=auth.uid()));
create policy "Evaluator creates templates" on public.interview_templates for insert to authenticated with check(owner_id=auth.uid() and exists(select 1 from public.profiles where id=auth.uid() and role in ('recruiter','admin')));
create policy "Owner removes template" on public.interview_templates for delete to authenticated using(owner_id=auth.uid());

create table public.notifications (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references public.profiles(id) on delete cascade,
 title text not null check(char_length(title) between 1 and 160), due_at timestamptz not null default now(),
 read_at timestamptz, emailed_at timestamptz, created_at timestamptz not null default now()
);
alter table public.notifications enable row level security;
revoke all on public.notifications from anon, authenticated;
grant select,delete on public.notifications to authenticated;
grant insert(user_id,title,due_at), update(read_at) on public.notifications to authenticated;
create policy "Own notifications" on public.notifications for select to authenticated using(user_id=auth.uid());
create policy "Own reminders" on public.notifications for insert to authenticated with check(user_id=auth.uid());
create policy "Mark own notifications" on public.notifications for update to authenticated using(user_id=auth.uid()) with check(user_id=auth.uid());
create policy "Delete own reminders" on public.notifications for delete to authenticated using(user_id=auth.uid());
create function public.session_completed_notice() returns trigger language plpgsql security definer set search_path='' as $$
begin
 if new.status='completed' and old.status<>'completed' then
 insert into public.notifications(user_id,title) values(new.user_id,'Interview completed. Your answers are ready for feedback.');
 end if;
 return new;
end; $$;
revoke all on function public.session_completed_notice() from public,anon,authenticated;
create trigger session_completion_notice after update on public.interview_sessions for each row execute function public.session_completed_notice();

insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('recordings','recordings',false,20971520,array['audio/webm','video/webm','audio/mp4','video/mp4']);
create function public.owns_recording_path(path text) returns boolean language sql stable security definer set search_path='' as $$
select split_part(path,'/',1)=auth.uid()::text and exists(select 1 from public.interview_sessions s where s.id::text=split_part(path,'/',2) and s.user_id=auth.uid()) and split_part(path,'/',3) ~ '^[0-4]\.(webm|mp4)$' and array_length(string_to_array(path,'/'),1)=3; $$;
revoke all on function public.owns_recording_path(text) from public;
grant execute on function public.owns_recording_path(text) to authenticated;
create policy "Own recordings read" on storage.objects for select to authenticated using(bucket_id='recordings' and public.owns_recording_path(name));
create policy "Own recordings insert" on storage.objects for insert to authenticated with check(bucket_id='recordings' and public.owns_recording_path(name));
create policy "Own recordings update" on storage.objects for update to authenticated using(bucket_id='recordings' and public.owns_recording_path(name)) with check(bucket_id='recordings' and public.owns_recording_path(name));
create policy "Own recordings remove" on storage.objects for delete to authenticated using(bucket_id='recordings' and public.owns_recording_path(name));

create table public.platform_settings(id boolean primary key default true check(id), ai_enabled boolean not null default true, model text not null default 'gpt-6-astra');
insert into public.platform_settings(id) values(true);
alter table public.platform_settings enable row level security;
create table public.audit_events(id bigint generated always as identity primary key, actor_id uuid, action text not null, created_at timestamptz not null default now());
alter table public.audit_events enable row level security;
revoke all on public.platform_settings, public.audit_events from anon, authenticated;
-- Explicit grants for server-only operations; browsers have no mutation grants.
grant all on public.interview_reports,public.evaluator_assignments,public.platform_settings,public.audit_events to service_role;
grant usage,select on sequence public.audit_events_id_seq to service_role;
commit;
