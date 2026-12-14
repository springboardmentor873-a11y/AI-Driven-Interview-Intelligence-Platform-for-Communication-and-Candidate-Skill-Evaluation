import smtplib
from datetime import datetime, timedelta
from io import StringIO

import pytest
from django.core import mail
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.analytics import admin_stats
from apps.interviews.models import InterviewSession, InterviewTemplate
from apps.notifications import delivery, emails, events, schedule, views
from apps.notifications.models import CATEGORY_FIELD, KIND_CATEGORY, PREFERENCE_DEFAULTS, Category, Kind, Notification, NotificationPreference
from apps.notifications.service import notify
from apps.system.models import AICall, AuditLog
from tests.test_milestone3_flow import SESSIONS, run_interview

BASE = "/api/notifications/"
ADMIN_EMAIL = "/api/admin/settings/email/"
NOW = timezone.now()
pytestmark = pytest.mark.django_db


@pytest.fixture
def boss(make_user):
    return make_user("boss@example.com", role="recruiter", first_name="Rita", last_name="Recruiter")


@pytest.fixture
def template(boss):
    return InterviewTemplate.objects.create(created_by=boss, title="Backend engineer", interview_type="hr")


@pytest.fixture
def me(make_user):
    return make_user("amandeep@example.com", first_name="Amandeep", last_name="Singh")


@pytest.fixture
def client(me, auth_client):
    return auth_client(me)


def session(user, *, template=None, status="scheduled", scheduled_at=None, created_at=None, started_at=None, ended_at=None):
    made = InterviewSession.objects.create(candidate=user, template=template, interview_type="hr", status=status, scheduled_at=scheduled_at, started_at=started_at, ended_at=ended_at)
    if created_at:
        InterviewSession.objects.filter(pk=made.pk).update(created_at=created_at)
        made.created_at = created_at
    return made


def titles(user):
    return [n.title for n in Notification.objects.filter(user=user).order_by("id")]


def pending(user, **kwargs):
    return Notification.objects.create(user=user, kind=Kind.RESULTS_READY, title=kwargs.pop("title", "Results"), body="Body", email_status=Notification.EmailStatus.PENDING, **kwargs)


# --- the kinds and categories are complete ---------------------------------------

def test_every_kind_has_a_category_and_every_category_a_preference():
    assert set(KIND_CATEGORY) == set(Kind)
    assert set(CATEGORY_FIELD) == set(Category) and set(CATEGORY_FIELD.values()) == set(PREFERENCE_DEFAULTS)
    assert all(CATEGORY_FIELD[category] for category in KIND_CATEGORY.values())


# --- notify() --------------------------------------------------------------------

def test_an_email_is_queued_when_the_person_wants_it(me):
    note = notify(me, Kind.RESULTS_READY, "Results", "Body", "/interview/1")
    assert note.email_status == "pending" and note.read_at is None and note.link == "/interview/1"


def test_candidate_activity_emails_are_off_until_the_person_turns_them_on(boss):
    assert notify(boss, Kind.CANDIDATE_STARTED, "Started").email_status == "none"
    NotificationPreference.objects.create(user=boss, email_activity=True)
    assert notify(boss, Kind.CANDIDATE_STARTED, "Started again").email_status == "pending"


def test_switching_a_category_off_means_no_email_but_the_notification_still_shows(me):
    NotificationPreference.objects.create(user=me, email_results=False)
    note = notify(me, Kind.RESULTS_READY, "Results")
    assert note is not None and note.email_status == "none"


def test_an_account_that_is_switched_off_gets_nothing(me):
    me.is_active = False
    me.save()
    assert notify(me, Kind.RESULTS_READY, "Results") is None and Notification.objects.count() == 0


def test_no_email_is_queued_for_a_person_with_no_address(make_user):
    nobody = make_user("x@example.com")
    nobody.email = ""
    nobody.save()
    assert notify(nobody, Kind.RESULTS_READY, "Results").email_status == "none"


def test_the_same_announcement_is_made_once(me, make_user):
    assert notify(me, Kind.RESULTS_READY, "A", dedupe_key="results:1") is not None
    assert notify(me, Kind.RESULTS_READY, "A again", dedupe_key="results:1") is None
    assert notify(make_user("other@example.com"), Kind.RESULTS_READY, "A", dedupe_key="results:1") is not None   # another person's own
    assert Notification.objects.count() == 2


def test_without_a_dedupe_key_every_call_makes_one(me):
    notify(me, Kind.RESULTS_READY, "A")
    notify(me, Kind.RESULTS_READY, "A")
    assert Notification.objects.count() == 2


def test_the_database_itself_refuses_a_repeat(me):
    Notification.objects.create(user=me, kind=Kind.RESULTS_READY, title="A", dedupe_key="k")
    with pytest.raises(IntegrityError), transaction.atomic():
        Notification.objects.create(user=me, kind=Kind.RESULTS_READY, title="B", dedupe_key="k")


def test_long_text_is_cut_to_fit(me):
    note = notify(me, Kind.RESULTS_READY, "T" * 500, "B" * 5000, "/" + "x" * 500)
    assert (len(note.title), len(note.body), len(note.link)) == (200, 1000, 200)


# --- scheduling an interview -----------------------------------------------------

def create(client, **body):
    return client.post(SESSIONS, {"interview_type": "hr", "question_count": 3, **body}, format="json")


def test_an_interview_can_be_planned_for_later(client, boss, template):
    when = timezone.now() + timedelta(days=2)
    response = create(client, template_id=template.id, scheduled_at=when.isoformat())
    assert response.status_code == 201 and response.data["scheduled_at"] is not None and response.data["status"] == "scheduled"
    note = Notification.objects.get(user=boss)
    assert note.kind == Kind.CANDIDATE_SCHEDULED and "Amandeep Singh scheduled Backend engineer" == note.title and note.body.startswith("Planned for ")


def test_planning_without_a_template_tells_no_recruiter(client):
    assert create(client, scheduled_at=(timezone.now() + timedelta(days=1)).isoformat()).status_code == 201
    assert Notification.objects.count() == 0


@pytest.mark.parametrize("delta,message", [
    (timedelta(days=-1), "at least 5 minutes"), (timedelta(minutes=1), "at least 5 minutes"), (timedelta(days=61), "within the next 60 days"),
])
def test_a_time_that_makes_no_sense_is_refused(client, delta, message):
    response = create(client, scheduled_at=(timezone.now() + delta).isoformat())
    assert response.status_code == 400 and message in str(response.data["scheduled_at"])
    assert InterviewSession.objects.count() == 0


def test_a_garbage_time_is_refused_and_null_means_now(client):
    assert create(client, scheduled_at="next tuesday").status_code == 400
    response = create(client, scheduled_at=None)
    assert response.status_code == 201 and response.data["scheduled_at"] is None


# --- what happens in an interview ------------------------------------------------

def test_the_recruiter_hears_when_a_candidate_starts_and_only_once(client, boss, template):
    sid = create(client, template_id=template.id).data["id"]
    client.post(f"{SESSIONS}{sid}/start/")
    client.post(f"{SESSIONS}{sid}/start/")
    note = Notification.objects.get(user=boss)
    assert (note.kind, note.title, note.link) == (Kind.CANDIDATE_STARTED, "Amandeep Singh started Backend engineer", "/recruiter/analytics?tab=sessions")


def test_scoring_tells_the_candidate_and_the_recruiter_once_each(client, me, boss, template):
    sid = run_interview(client)
    InterviewSession.objects.filter(pk=sid).update(template=template)
    assert client.post(f"{SESSIONS}{sid}/score/").status_code == 200
    assert client.post(f"{SESSIONS}{sid}/score/").status_code == 200   # scoring again must not announce again
    mine, theirs = Notification.objects.get(user=me), Notification.objects.get(user=boss)
    assert (mine.kind, mine.title, mine.link) == (Kind.RESULTS_READY, "Your interview results are ready", f"/interview/{sid}")
    assert "Overall score" in mine.body and "out of 100" in mine.body
    assert (theirs.kind, theirs.title, theirs.link) == (Kind.CANDIDATE_FINISHED, "Amandeep Singh finished Backend engineer", f"/recruiter/candidates/{me.id}")


def test_a_practice_interview_only_tells_the_candidate(client, me, boss):
    sid = run_interview(client)
    client.post(f"{SESSIONS}{sid}/score/")
    assert [n.kind for n in Notification.objects.all()] == [Kind.RESULTS_READY] and Notification.objects.filter(user=boss).count() == 0
    assert "HR interview" in Notification.objects.get(user=me).body


def test_a_notification_problem_never_breaks_an_interview(client, template, monkeypatch):
    monkeypatch.setattr(events, "notify", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("mail system down")))
    sid = create(client, template_id=template.id, scheduled_at=(timezone.now() + timedelta(days=1)).isoformat()).data["id"]
    assert client.post(f"{SESSIONS}{sid}/start/").status_code == 200
    run = run_interview(client)
    assert client.post(f"{SESSIONS}{run}/score/").status_code == 200


# --- reminders that run on a timer -----------------------------------------------

def planned(user, hours_ahead, *, booked_hours_ahead, template=None, now=NOW, **kwargs):
    """An interview planned for `hours_ahead` from `now`, booked `booked_hours_ahead` before it."""
    when = now + timedelta(hours=hours_ahead)
    return session(user, template=template, scheduled_at=when, created_at=when - timedelta(hours=booked_hours_ahead), **kwargs)


def test_the_first_reminder_comes_a_day_ahead_and_only_once(me):
    planned(me, 20, booked_hours_ahead=72)
    assert schedule.run_due(NOW)["reminders"] == 1
    assert schedule.run_due(NOW)["reminders"] == 0
    note = Notification.objects.get(user=me)
    assert (note.title, note.kind) == ("Your interview is coming up", Kind.INTERVIEW_REMINDER) and "HR interview is planned for" in note.body


def test_nothing_is_sent_for_an_interview_more_than_a_day_away(me):
    planned(me, 30, booked_hours_ahead=72)
    assert schedule.run_due(NOW)["reminders"] == 0


def test_the_last_reminder_comes_in_the_final_hour_and_is_a_second_message(me):
    planned(me, 20, booked_hours_ahead=72)
    schedule.run_due(NOW)
    later = NOW + timedelta(hours=19.5)
    assert schedule.run_due(later)["reminders"] == 1
    assert titles(me) == ["Your interview is coming up", "Your interview starts soon"]
    assert schedule.run_due(later)["reminders"] == 0


def test_an_interview_booked_for_this_afternoon_gets_only_the_last_reminder(me):
    planned(me, 0.5, booked_hours_ahead=3)
    schedule.run_due(NOW)
    assert titles(me) == ["Your interview starts soon"]


def test_an_interview_booked_a_few_minutes_ahead_gets_no_reminder(me):
    planned(me, 0.5, booked_hours_ahead=0.7)
    assert schedule.run_due(NOW)["reminders"] == 0


def test_no_reminder_for_an_interview_that_has_started_or_been_cancelled(me):
    planned(me, 20, booked_hours_ahead=72, status="in_progress")
    planned(me, 20, booked_hours_ahead=72, status="cancelled")
    assert schedule.run_due(NOW)["reminders"] == 0


def test_a_missed_interview_is_pointed_out_once_after_two_hours(me):
    planned(me, -1, booked_hours_ahead=48)
    assert schedule.run_due(NOW)["reminders"] == 0           # only an hour late
    planned(me, -3, booked_hours_ahead=48)
    assert schedule.run_due(NOW)["reminders"] == 1 and schedule.run_due(NOW)["reminders"] == 0
    assert titles(me) == ["You missed your scheduled interview"]


def test_an_interview_missed_long_ago_is_forgotten(me):
    planned(me, -24 * 8, booked_hours_ahead=24 * 10)
    assert schedule.run_due(NOW)["reminders"] == 0


def test_an_interview_left_open_for_hours_gets_a_nudge_once(me):
    session(me, status="in_progress", started_at=NOW - timedelta(hours=4))
    session(me, status="in_progress", started_at=NOW - timedelta(hours=1))
    session(me, status="in_progress", started_at=NOW - timedelta(days=8))
    assert schedule.run_due(NOW)["waiting"] == 1 and schedule.run_due(NOW)["waiting"] == 0
    assert titles(me) == ["Pick up where you left off"]


def test_an_interview_never_started_gets_a_nudge_after_a_day(me):
    session(me, created_at=NOW - timedelta(hours=30))
    session(me, created_at=NOW - timedelta(hours=2))
    assert schedule.run_due(NOW)["waiting"] == 1 and titles(me) == ["Your interview is waiting for you"]


def finished(user, days_ago, now=NOW):
    return session(user, status="completed", started_at=now - timedelta(days=days_ago, minutes=10), ended_at=now - timedelta(days=days_ago))


def test_a_candidate_who_has_gone_quiet_gets_one_nudge_every_two_weeks(me):
    finished(me, 10)
    assert schedule.run_due(NOW)["nudges"] == 1
    assert schedule.run_due(NOW)["nudges"] == 0
    assert schedule.run_due(NOW + timedelta(days=8))["nudges"] == 0      # asked recently
    assert schedule.run_due(NOW + timedelta(days=15))["nudges"] == 1     # asked again after two weeks
    note = Notification.objects.filter(user=me).last()
    assert (note.title, note.link) == ("Keep your practice going", "/interview") and "days since your last interview" in note.body


@pytest.mark.parametrize("days", [3, 100])
def test_no_nudge_when_they_practised_recently_or_left_months_ago(me, days):
    finished(me, days)
    assert schedule.run_due(NOW)["nudges"] == 0


def test_no_nudge_for_someone_with_an_interview_open_or_who_never_practised(me, make_user):
    finished(me, 10)
    session(me)                                    # an interview waiting to be taken
    make_user("never@example.com")                  # has not done one yet
    assert schedule.run_due(NOW)["nudges"] == 0


def test_no_nudge_for_recruiters_or_switched_off_accounts(boss, me):
    finished(boss, 10)
    finished(me, 10)
    me.is_active = False
    me.save()
    assert schedule.run_due(NOW)["nudges"] == 0


def test_the_work_of_one_run_is_limited(make_user, monkeypatch):
    for index in range(5):
        finished(make_user(f"c{index}@example.com"), 10)
    monkeypatch.setattr(schedule, "BATCH", 2)
    assert schedule.run_due(NOW)["nudges"] == 2 and schedule.run_due(NOW)["nudges"] == 2 and schedule.run_due(NOW)["nudges"] == 1


def failing_calls(ok, failed, minutes_ago=10):
    for index in range(ok + failed):
        call = AICall.objects.create(purpose="feedback", ok=index < ok)
        AICall.objects.filter(pk=call.pk).update(created_at=NOW - timedelta(minutes=minutes_ago))


def test_admins_are_told_once_when_the_ai_is_failing(make_user):
    one, two = make_user("a1@example.com", role="admin"), make_user("a2@example.com", role="admin")
    gone = make_user("gone@example.com", role="admin")
    gone.is_active = False
    gone.save()
    failing_calls(ok=2, failed=4)
    assert schedule.run_due(NOW)["ai_alerts"] == 2 and schedule.run_due(NOW)["ai_alerts"] == 0
    note = Notification.objects.get(user=one)
    assert (note.kind, note.link) == (Kind.AI_DEGRADED, "/admin/analytics?tab=ai") and "4 of 6 AI calls failed" in note.body
    assert Notification.objects.filter(user=two).count() == 1 and Notification.objects.filter(user=gone).count() == 0
    assert schedule.run_due(NOW + timedelta(hours=7))["ai_alerts"] == 0   # the calls are now more than an hour old


def test_no_ai_alert_with_too_few_calls_or_when_most_worked(make_user):
    make_user("a1@example.com", role="admin")
    failing_calls(ok=0, failed=4)
    assert schedule.run_due(NOW)["ai_alerts"] == 0
    AICall.objects.all().delete()
    failing_calls(ok=8, failed=2)
    assert schedule.run_due(NOW)["ai_alerts"] == 0


def test_the_ai_alert_can_repeat_in_a_new_six_hour_period(make_user):
    make_user("a1@example.com", role="admin")
    morning = timezone.make_aware(datetime(2026, 11, 30, 7, 0))   # fixed times, so the answer never depends on the clock
    evening = morning + timedelta(hours=7)

    def six_failures_before(moment):
        AICall.objects.all().delete()
        for _ in range(6):
            call = AICall.objects.create(purpose="feedback", ok=False)
            AICall.objects.filter(pk=call.pk).update(created_at=moment - timedelta(minutes=5))

    six_failures_before(morning)
    assert schedule.run_due(morning)["ai_alerts"] == 1 and schedule.run_due(morning)["ai_alerts"] == 0
    six_failures_before(evening)
    assert schedule.run_due(evening)["ai_alerts"] == 1


def test_old_notifications_are_cleaned_up(me):
    keep_new = notify(me, Kind.RESULTS_READY, "new")
    keep_unread = notify(me, Kind.RESULTS_READY, "unread but old")
    old_read = notify(me, Kind.RESULTS_READY, "read a long time ago")
    ancient = notify(me, Kind.RESULTS_READY, "ancient")
    Notification.objects.filter(pk=keep_unread.pk).update(created_at=NOW - timedelta(days=100))
    Notification.objects.filter(pk=old_read.pk).update(created_at=NOW - timedelta(days=100), read_at=NOW - timedelta(days=95))
    Notification.objects.filter(pk=ancient.pk).update(created_at=NOW - timedelta(days=200))
    assert schedule.run_due(NOW)["cleaned_up"] == 2
    assert set(Notification.objects.values_list("title", flat=True)) == {"new", "unread but old"} and keep_new


# --- sending email ---------------------------------------------------------------

def test_a_waiting_email_is_sent_with_a_link_and_an_unsubscribe(me, settings):
    settings.FRONTEND_URL = "https://app.example.com"
    settings.PUBLIC_API_URL = "https://api.example.com"
    note = pending(me, title="Your interview results are ready", link="/interview/9")
    assert delivery.deliver_pending(NOW) == {"sent": 1}
    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == ["amandeep@example.com"] and message.subject == "SmartHire: Your interview results are ready"
    assert "https://app.example.com/interview/9" in message.body and "https://app.example.com/unsubscribe?token=" in message.body
    html = message.alternatives[0][0]
    assert message.alternatives[0][1] == "text/html" and "See my results" in html and "https://app.example.com/interview/9" in html
    token = emails.unsubscribe_token(me)
    assert message.extra_headers["List-Unsubscribe"] == f"<https://api.example.com/api/notifications/unsubscribe/?token={token}>"
    assert message.extra_headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    note.refresh_from_db()
    assert note.email_status == "sent" and note.email_sent_at is not None and note.email_error == ""


def test_an_email_is_never_sent_twice(me):
    pending(me)
    delivery.deliver_pending(NOW)
    assert delivery.deliver_pending(NOW) == {} and len(mail.outbox) == 1


def test_text_typed_by_users_cannot_become_markup_in_the_email(me):
    note = pending(me, title="<script>alert(1)</script> & co", link="/x")
    note.body = "Line one\nLine two <b>bold</b>"
    note.save()
    delivery.deliver_pending(NOW)
    html = mail.outbox[0].alternatives[0][0]
    assert "<script>" not in html and "&lt;script&gt;alert(1)&lt;/script&gt; &amp; co" in html
    assert "Line one<br>Line two &lt;b&gt;bold&lt;/b&gt;" in html


def test_a_title_with_a_line_break_cannot_add_email_headers(me):
    pending(me, title="Hello\nBcc: evil@example.com")
    assert delivery.deliver_pending(NOW) == {"sent": 1}
    message = mail.outbox[0]
    assert "\n" not in message.subject and message.subject == "SmartHire: Hello Bcc: evil@example.com" and message.bcc == []


def test_the_oldest_waiting_email_goes_first_and_a_run_has_a_limit(me):
    for index in range(5):
        pending(me, title=f"N{index}")
    assert delivery.deliver_pending(NOW, limit=2) == {"sent": 2}
    assert [m.subject for m in mail.outbox] == ["SmartHire: N0", "SmartHire: N1"]
    assert Notification.objects.filter(email_status="pending").count() == 3


def test_emails_to_switched_off_accounts_or_with_no_address_are_dropped(make_user):
    off = make_user("off@example.com")
    off.is_active = False
    off.save()
    nobody = make_user("n@example.com")
    nobody.email = ""
    nobody.save()
    a, b = pending(off), pending(nobody)
    assert delivery.deliver_pending(NOW) == {"skipped": 2} and mail.outbox == []
    a.refresh_from_db(), b.refresh_from_db()
    assert a.email_status == b.email_status == "skipped" and "switched off" in a.email_error


def test_an_email_that_waited_too_long_is_dropped(me):
    note = pending(me)
    assert delivery.deliver_pending(NOW + timedelta(hours=49)) == {"skipped": 1}
    note.refresh_from_db()
    assert note.email_status == "skipped" and note.email_error == "Too old to send."


def test_nobody_gets_more_than_the_daily_limit(me, make_user, settings):
    settings.NOTIFY_DAILY_EMAIL_CAP = 2
    other = make_user("other@example.com")
    for _ in range(2):
        Notification.objects.create(user=me, kind=Kind.RESULTS_READY, title="done", email_status="sent", email_sent_at=NOW - timedelta(hours=3))
    blocked, fine = pending(me), pending(other)
    assert delivery.deliver_pending(NOW) == {"sent": 1, "skipped": 1}
    blocked.refresh_from_db(), fine.refresh_from_db()
    assert blocked.email_status == "skipped" and blocked.email_error == "Daily email limit reached." and fine.email_status == "sent"
    # emails sent more than a day ago do not count
    Notification.objects.filter(user=me, email_status="sent").update(email_sent_at=NOW - timedelta(hours=30))
    later = pending(me)
    assert delivery.deliver_pending(NOW) == {"sent": 1}
    later.refresh_from_db()
    assert later.email_status == "sent"


@pytest.fixture
def breaking_send(monkeypatch):
    """Make sending fail with the exceptions given (one per call), then work."""
    def install(*failures):
        queue = list(failures)
        real = mail.EmailMultiAlternatives.send

        def send(self, *a, **k):
            if queue:
                failure = queue.pop(0)
                if failure is not None:
                    raise failure
            return real(self, *a, **k)

        monkeypatch.setattr(mail.EmailMultiAlternatives, "send", send)
    return install


def test_a_failed_email_is_tried_again_after_a_growing_pause_and_then_given_up_on(me, breaking_send):
    breaking_send(*[ValueError("boom")] * 5)
    note = pending(me)
    clock = NOW
    expected = ["retrying", "retrying", "retrying", "retrying", "failed"]
    for attempt, outcome in enumerate(expected, start=1):
        assert delivery.deliver_pending(clock) == {outcome: 1}
        note.refresh_from_db()
        assert note.email_attempts == attempt and note.email_error == "ValueError: boom"
        assert delivery.deliver_pending(clock) in ({"waiting": 1}, {})       # not again straight away
        clock += timedelta(minutes=2 ** attempt + 1)
    assert note.email_status == "failed" and mail.outbox == []
    assert delivery.deliver_pending(clock + timedelta(days=1)) == {}       # and no more tries


def test_a_retry_that_works_is_recorded_as_sent(me, breaking_send):
    breaking_send(ValueError("once"))
    note = pending(me)
    delivery.deliver_pending(NOW)
    assert delivery.deliver_pending(NOW + timedelta(minutes=5)) == {"sent": 1}
    note.refresh_from_db()
    assert note.email_status == "sent" and note.email_attempts == 1 and note.email_error == ""


def test_when_the_mail_server_is_unusable_the_rest_wait_for_the_next_run(me, make_user, breaking_send):
    breaking_send(smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted"))
    first, second, third = pending(me), pending(make_user("b@example.com")), pending(make_user("c@example.com"))
    assert delivery.deliver_pending(NOW) == {"retrying": 1}
    first.refresh_from_db(), second.refresh_from_db(), third.refresh_from_db()
    assert (first.email_attempts, second.email_attempts, third.email_attempts) == (1, 0, 0)
    assert first.email_error.startswith("SMTPAuthenticationError") and "\n" not in first.email_error


def test_an_ordinary_problem_with_one_email_does_not_stop_the_others(me, make_user, breaking_send):
    breaking_send(ValueError("bad"), None, None)
    pending(me), pending(make_user("b@example.com")), pending(make_user("c@example.com"))
    assert delivery.deliver_pending(NOW) == {"retrying": 1, "sent": 2}
    assert len(mail.outbox) == 2


@pytest.mark.parametrize("error,kind", [
    (smtplib.SMTPAuthenticationError(535, b"x"), "auth"), (smtplib.SMTPRecipientsRefused({}), "refused"), (smtplib.SMTPSenderRefused(550, b"x", "a"), "refused"),
    (TimeoutError("slow"), "timeout"), (ConnectionRefusedError("no"), "connection"), (smtplib.SMTPServerDisconnected("gone"), "connection"),
    (smtplib.SMTPConnectError(421, b"x"), "connection"), (ValueError("?"), "other"),
])
def test_errors_get_a_short_reason(error, kind):
    assert delivery.classify_error(error) == kind


def test_an_error_description_is_one_short_line():
    text = delivery.describe(RuntimeError("line one\nline two " + "x" * 500))
    assert "\n" not in text and len(text) <= 200 and text.startswith("RuntimeError: line one line two")


# --- unsubscribe tokens ----------------------------------------------------------

def test_a_token_names_the_person_and_nobody_else(me, make_user):
    token = emails.unsubscribe_token(me)
    assert emails.user_id_from_token(token) == me.id
    assert emails.user_id_from_token(token + "x") is None and emails.user_id_from_token("") is None and emails.user_id_from_token("nonsense") is None
    assert emails.user_id_from_token(emails.unsubscribe_token(make_user("o@example.com"))) != me.id


def test_a_token_expires(me, monkeypatch):
    token = emails.unsubscribe_token(me)
    monkeypatch.setattr(emails, "TOKEN_MAX_AGE", -1)
    assert emails.user_id_from_token(token) is None


# --- the API ---------------------------------------------------------------------

@pytest.mark.parametrize("method,url", [("get", BASE), ("get", BASE + "unread-count/"), ("post", BASE + "read-all/"), ("get", BASE + "preferences/"),
                                        ("patch", BASE + "preferences/"), ("post", BASE + "1/read/"), ("delete", BASE + "1/")])
def test_signed_out_is_401(api, method, url):
    assert getattr(api, method)(url).status_code == 401


def test_you_see_only_your_own_newest_first(client, me, boss):
    notify(me, Kind.RESULTS_READY, "first")
    notify(me, Kind.RESULTS_READY, "second")
    notify(boss, Kind.CANDIDATE_STARTED, "not yours")
    data = client.get(BASE).json()
    assert [r["title"] for r in data["results"]] == ["second", "first"] and data["count"] == 2 and data["unread_count"] == 2
    assert set(data["results"][0]) == {"id", "kind", "kind_label", "title", "body", "link", "created_at", "read"}
    assert data["results"][0]["kind_label"] == "Results ready" and data["results"][0]["read"] is False


def test_unread_filter_paging_and_validation(client, me):
    for index in range(5):
        notify(me, Kind.RESULTS_READY, f"n{index}")
    Notification.objects.filter(title__in=["n0", "n1"]).update(read_at=NOW)
    unread = client.get(BASE, {"unread": "1"}).json()
    assert unread["count"] == 3 and unread["unread_count"] == 3 and [r["title"] for r in unread["results"]] == ["n4", "n3", "n2"]
    assert [r["title"] for r in client.get(BASE, {"limit": 2, "offset": 1}).json()["results"]] == ["n3", "n2"]
    for params in ({"limit": 0}, {"limit": 51}, {"limit": "x"}, {"offset": -1}):
        assert client.get(BASE, params).status_code == 400


def test_the_unread_count_is_cheap_and_correct(client, me, django_assert_max_num_queries):
    notify(me, Kind.RESULTS_READY, "a")
    notify(me, Kind.RESULTS_READY, "b")
    Notification.objects.filter(title="a").update(read_at=NOW)
    with django_assert_max_num_queries(1):
        assert client.get(BASE + "unread-count/").json() == {"unread_count": 1}


def test_the_list_takes_a_fixed_number_of_queries(client, me, django_assert_max_num_queries):
    for index in range(30):
        notify(me, Kind.RESULTS_READY, f"n{index}")
    with django_assert_max_num_queries(3):
        assert client.get(BASE, {"limit": 50}).status_code == 200


def test_marking_read_is_remembered_and_repeating_it_is_harmless(client, me):
    note = notify(me, Kind.RESULTS_READY, "a")
    assert client.post(f"{BASE}{note.id}/read/").json() == {"id": note.id, "read": True}
    note.refresh_from_db()
    first = note.read_at
    client.post(f"{BASE}{note.id}/read/")
    note.refresh_from_db()
    assert note.read_at == first and client.get(BASE + "unread-count/").json() == {"unread_count": 0}


def test_other_peoples_notifications_cannot_be_touched(client, boss):
    theirs = notify(boss, Kind.CANDIDATE_STARTED, "theirs")
    assert client.post(f"{BASE}{theirs.id}/read/").status_code == 404 and client.delete(f"{BASE}{theirs.id}/").status_code == 404
    theirs.refresh_from_db()
    assert theirs.read_at is None and Notification.objects.filter(pk=theirs.pk).exists()
    assert client.post(f"{BASE}99999/read/").json() == client.post(f"{BASE}{theirs.id}/read/").json()


def test_read_all_only_touches_your_own(client, me, boss):
    notify(me, Kind.RESULTS_READY, "a")
    notify(me, Kind.RESULTS_READY, "b")
    theirs = notify(boss, Kind.CANDIDATE_STARTED, "theirs")
    assert client.post(BASE + "read-all/").json() == {"updated": 2}
    theirs.refresh_from_db()
    assert theirs.read_at is None and client.post(BASE + "read-all/").json() == {"updated": 0}


def test_you_can_delete_your_own(client, me):
    note = notify(me, Kind.RESULTS_READY, "a")
    assert client.delete(f"{BASE}{note.id}/").status_code == 204 and Notification.objects.count() == 0


# --- email choices ---------------------------------------------------------------

def group_map(response):
    return {g["key"]: g["enabled"] for g in response.json()["groups"]}


def test_each_role_sees_only_the_choices_that_apply_to_it(client, auth_client, boss, make_user):
    assert group_map(client.get(BASE + "preferences/")) == {"reminders": True, "results": True}
    assert group_map(auth_client(boss).get(BASE + "preferences/")) == {"results": True, "activity": False}
    assert group_map(auth_client(make_user("ad@example.com", role="admin")).get(BASE + "preferences/")) == {"system": True}
    assert all(g["description"] for g in client.get(BASE + "preferences/").json()["groups"])


def test_a_choice_can_be_changed_and_is_remembered(client, me):
    response = client.patch(BASE + "preferences/", {"reminders": False}, format="json")
    assert response.status_code == 200 and group_map(response) == {"reminders": False, "results": True}
    assert group_map(client.get(BASE + "preferences/")) == {"reminders": False, "results": True}
    assert notify(me, Kind.PRACTICE_NUDGE, "nudge").email_status == "none" and notify(me, Kind.RESULTS_READY, "r").email_status == "pending"


def test_switching_a_category_off_drops_the_emails_already_waiting_for_it(client, me):
    reminder = notify(me, Kind.PRACTICE_NUDGE, "nudge")
    result = notify(me, Kind.RESULTS_READY, "result")
    client.patch(BASE + "preferences/", {"reminders": False}, format="json")
    reminder.refresh_from_db(), result.refresh_from_db()
    assert (reminder.email_status, reminder.email_error) == ("skipped", "Switched off in the settings.") and result.email_status == "pending"


@pytest.mark.parametrize("body", [{}, {"nonsense": True}, {"activity": True}, {"reminders": "false"}, {"reminders": None}, {"reminders": 0}])
def test_bad_choices_are_refused(client, body):
    assert client.patch(BASE + "preferences/", body, format="json").status_code == 400
    assert NotificationPreference.objects.count() == 0


# --- stop all emails -------------------------------------------------------------

def test_the_stop_link_switches_everything_off_without_signing_in(api, me, boss):
    waiting = notify(me, Kind.RESULTS_READY, "waiting")
    other = notify(boss, Kind.CANDIDATE_FINISHED, "someone else's")
    response = api.post(BASE + "unsubscribe/", {"token": emails.unsubscribe_token(me)}, format="json")
    assert response.status_code == 200 and response.json() == {"ok": True}
    preference = NotificationPreference.objects.get(user=me)
    assert not any([preference.email_reminders, preference.email_results, preference.email_activity, preference.email_system])
    waiting.refresh_from_db(), other.refresh_from_db()
    assert (waiting.email_status, waiting.email_error) == ("skipped", "Unsubscribed.") and other.email_status == "pending"
    assert notify(me, Kind.RESULTS_READY, "later").email_status == "none"      # still shown in the app, never emailed
    assert not NotificationPreference.objects.filter(user=boss).exists()


def test_the_one_click_form_of_the_link_works_too(api, me):
    response = api.post(BASE + f"unsubscribe/?token={emails.unsubscribe_token(me)}", "List-Unsubscribe=One-Click", content_type="application/x-www-form-urlencoded")
    assert response.status_code == 200 and NotificationPreference.objects.get(user=me).email_results is False


@pytest.mark.parametrize("token", ["", "garbage", "abc:def:ghi"])
def test_a_wrong_link_is_refused(api, me, token):
    response = api.post(BASE + "unsubscribe/", {"token": token}, format="json")
    assert response.status_code == 400 and "not valid" in response.json()["detail"]
    assert NotificationPreference.objects.count() == 0


def test_an_expired_link_is_refused(api, me, monkeypatch):
    token = emails.unsubscribe_token(me)
    monkeypatch.setattr(emails, "TOKEN_MAX_AGE", -1)
    assert api.post(BASE + "unsubscribe/", {"token": token}, format="json").status_code == 400


def test_the_stop_link_cannot_be_opened_with_get(api):
    assert api.get(BASE + "unsubscribe/").status_code == 405


def test_the_stop_link_is_rate_limited(api, monkeypatch):
    monkeypatch.setattr(views.UnsubscribeThrottle, "THROTTLE_RATES", {"unsubscribe": "3/hour"})
    assert [api.post(BASE + "unsubscribe/", {"token": "x"}, format="json").status_code for _ in range(4)] == [400, 400, 400, 429]


# --- admin email page ------------------------------------------------------------

@pytest.fixture
def admin(make_user):
    return make_user("admin@example.com", role="admin")


@pytest.mark.parametrize("method,url", [("get", ADMIN_EMAIL), ("post", ADMIN_EMAIL + "test/")])
def test_only_admins_can_see_or_test_email_settings(api, make_user, auth_client, method, url):
    assert getattr(api, method)(url).status_code == 401
    for role in ("candidate", "recruiter"):
        assert getattr(auth_client(make_user(f"{role}@example.com", role=role)), method)(url).status_code == 403


def test_the_status_shows_how_mail_is_set_up_without_the_password(auth_client, admin, settings, me):
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST, settings.EMAIL_PORT, settings.EMAIL_USE_TLS = "smtp.gmail.com", 587, True
    settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD = "smarthire.app@gmail.com", "supersecretapppassword"
    settings.DEFAULT_FROM_EMAIL = "SmartHire <smarthire.app@gmail.com>"
    pending(me)
    Notification.objects.create(user=me, kind=Kind.RESULTS_READY, title="a", email_status="sent", email_sent_at=timezone.now())
    Notification.objects.create(user=me, kind=Kind.RESULTS_READY, title="b", email_status="failed", email_attempts=5, email_last_try_at=timezone.now(), email_error="SMTPAuthenticationError: bad")
    data = auth_client(admin).get(ADMIN_EMAIL).json()
    assert (data["backend"], data["configured"], data["host"], data["port"], data["uses_tls"]) == ("smtp", True, "smtp.gmail.com", 587, True)
    assert data["account"] == "s***@gmail.com" and data["from_address"] == "SmartHire <smarthire.app@gmail.com>"
    assert data["stats"] == {"waiting": 1, "retrying": 0, "sent_last_24_hours": 1, "failed_last_24_hours": 1}
    assert data["recent_problems"] == [{"at": data["recent_problems"][0]["at"], "kind": "results_ready", "to": "a***@example.com", "attempts": 5, "status": "failed", "error": "SMTPAuthenticationError: bad"}]
    assert "supersecretapppassword" not in str(data) and "smarthire.app@gmail.com" not in str(data["account"])


def test_the_status_says_when_mail_is_only_printed_to_the_log(auth_client, admin, settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    data = auth_client(admin).get(ADMIN_EMAIL).json()
    assert (data["backend"], data["configured"], data["host"], data["port"]) == ("console", False, "", None)


def test_a_test_email_goes_only_to_the_admin_and_is_audited(auth_client, admin):
    data = auth_client(admin).post(ADMIN_EMAIL + "test/").json()
    assert data["ok"] is True and data["to"] == "a***@example.com"
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["admin@example.com"] and "test email" in mail.outbox[0].subject
    entry = AuditLog.objects.get()
    assert (entry.action, entry.actor, entry.details) == ("settings.email_tested", admin, {"ok": True, "error_kind": ""})


def test_a_failed_test_says_why(auth_client, admin, breaking_send):
    breaking_send(smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted"))
    data = auth_client(admin).post(ADMIN_EMAIL + "test/").json()
    assert data["ok"] is False and data["error_kind"] == "auth" and "SMTPAuthenticationError" in data["message"]
    assert AuditLog.objects.get().details == {"ok": False, "error_kind": "auth"}


def test_test_emails_are_rate_limited(auth_client, admin, monkeypatch):
    from apps.notifications import admin_views
    monkeypatch.setattr(admin_views.EmailTestThrottle, "THROTTLE_RATES", {"email_test": "2/hour"})
    client = auth_client(admin)
    assert [client.post(ADMIN_EMAIL + "test/").status_code for _ in range(3)] == [200, 200, 429]


def test_the_admin_feed_describes_email_tests(auth_client, admin):
    auth_client(admin).post(ADMIN_EMAIL + "test/")
    summaries = [r["summary"] for r in admin_stats.activity("admin", 10)["results"]]
    assert "admin@example.com sent a test email (it worked)" in summaries


# --- the timer command -----------------------------------------------------------

def test_the_command_makes_notifications_and_sends_their_emails(me):
    session(me, status="in_progress", started_at=timezone.now() - timedelta(hours=5))
    out = StringIO()
    call_command("notifications_tick", stdout=out)
    assert titles(me) == ["Pick up where you left off"] and len(mail.outbox) == 1
    assert "made" in out.getvalue() and "'sent': 1" in out.getvalue()


def test_the_command_can_skip_email(me):
    session(me, status="in_progress", started_at=timezone.now() - timedelta(hours=5))
    call_command("notifications_tick", "--no-email", stdout=StringIO())
    assert len(mail.outbox) == 0 and Notification.objects.get().email_status == "pending"


def test_a_failing_step_does_not_stop_the_command(me, monkeypatch):
    pending(me)
    monkeypatch.setattr(schedule, "run_due", lambda now: (_ for _ in ()).throw(RuntimeError("database hiccup")))
    out, err = StringIO(), StringIO()
    call_command("notifications_tick", stdout=out, stderr=err)
    assert "database hiccup" in err.getvalue() and len(mail.outbox) == 1


def test_loop_mode_keeps_going_until_stopped(me, monkeypatch):
    import apps.notifications.management.commands.notifications_tick as command
    pauses = []

    def pause(seconds):
        pauses.append(seconds)
        if len(pauses) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(command.time, "sleep", pause)
    out = StringIO()
    call_command("notifications_tick", "--loop", "60", stdout=out)
    assert pauses == [60, 60] and "Stopped." in out.getvalue() and out.getvalue().count("made") == 2
