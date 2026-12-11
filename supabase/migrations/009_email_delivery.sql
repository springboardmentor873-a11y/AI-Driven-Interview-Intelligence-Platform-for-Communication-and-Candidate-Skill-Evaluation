begin;
alter table public.notifications add column kind text not null default 'practice' check(kind in ('practice','session'));
alter table public.notifications add column delivery_attempts integer not null default 0;
alter table public.notifications add column delivery_lease uuid;
alter table public.notifications add column delivery_after timestamptz;
grant all on public.notifications to service_role;

create or replace function public.session_completed_notice() returns trigger language plpgsql security definer set search_path='' as $$
begin
 if new.status='completed' and old.status<>'completed' then
 insert into public.notifications(user_id,title,kind) values(new.user_id,'Interview completed. Your answers are ready for feedback.','session');
 end if;
 return new;
end; $$;

-- Atomic claims prevent concurrent workers from sending the same reminder.
-- A crash after SMTP acceptance can still cause a retry: SMTP is not exactly-once.
create function public.claim_reminder_emails() returns table(id uuid, title text, recipient text, lease uuid)
language plpgsql security definer set search_path='' as $$
begin
 return query
 with due as (
  select n.id from public.notifications n
  join public.profiles p on p.id=n.user_id
  join auth.users u on u.id=n.user_id
  where n.emailed_at is null and n.read_at is null and n.due_at<=now()
   and n.due_at>now()-interval '24 hours' and n.delivery_attempts<3
   and (n.delivery_after is null or n.delivery_after<=now())
   and u.email_confirmed_at is not null and u.email is not null
   and ((n.kind='practice' and p.practice_reminders) or (n.kind='session' and p.email_updates))
  order by n.due_at limit 20 for update of n skip locked
 ), claimed as (
  update public.notifications n set delivery_lease=gen_random_uuid(), delivery_after=now()+interval '10 minutes', delivery_attempts=n.delivery_attempts+1
  from due where n.id=due.id returning n.id,n.title,n.user_id,n.delivery_lease
 ) select c.id,c.title,u.email::text,c.delivery_lease from claimed c join auth.users u on u.id=c.user_id;
end; $$;
revoke all on function public.claim_reminder_emails() from public,anon,authenticated;
grant execute on function public.claim_reminder_emails() to service_role;
create index notifications_delivery_due on public.notifications(due_at) where emailed_at is null and read_at is null;
commit;
