import csv
import io
import re
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone

import pdfplumber
import pytest
from django.utils import timezone

from apps.ai import gemini
from apps.analytics import recruiter as rec
from apps.interviews.models import InterviewSession, InterviewTemplate
from apps.reports import csv_export, pdf
from apps.reports.views import ReportThrottle
from apps.scoring.models import Score
from apps.system.models import AuditLog
from tests.test_analytics_candidate import answer, make_scored
from tests.test_milestone3_flow import AI_FEEDBACK, SESSIONS, SPOKEN, fake_gemini, run_interview

BASE = "/api/reports/"
SUMMARY = BASE + "candidate/summary/pdf/"
CSV = BASE + "recruiter/candidates.csv"


def pdf_text(content):
    with pdfplumber.open(io.BytesIO(content)) as document:
        return "\n".join(page.extract_text() or "" for page in document.pages), len(document.pages)


def text_of(response):
    assert response.status_code == 200, response.content[:200]
    return pdf_text(response.content)[0]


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
def full_interview(me, auth_client, settings, monkeypatch, template):
    """A real interview taken through the API, scored, with written feedback, on the recruiter's template."""
    settings.GEMINI_API_KEY = "key"
    client = auth_client(me)
    sid = run_interview(client)
    monkeypatch.setattr(gemini, "generate_json", fake_gemini(sid, []))
    client.post(f"{SESSIONS}{sid}/score/")
    client.post(f"{SESSIONS}{sid}/feedback/")
    InterviewSession.objects.filter(pk=sid).update(template=template, started_at=timezone.now() - timedelta(minutes=14), ended_at=timezone.now())
    return sid


# --- the helpers -----------------------------------------------------------------

def test_text_is_escaped_so_user_text_is_never_markup():
    assert pdf.text("<b>Eve</b> & Co") == "&lt;b&gt;Eve&lt;/b&gt; &amp; Co"
    assert pdf.text("a\nb") == "a<br/>b"


def test_letters_the_font_cannot_draw_become_question_marks():
    assert pdf.safe("Łukasz Ñandú é ✓ →") == "Łukasz Ñandú é ✓ →"
    assert pdf.safe("अमन") == "???"
    assert pdf.safe("a\x00b\x07c") == "abc"
    assert pdf.safe(None) == ""


def test_number_and_date_formats():
    assert [pdf.score_text(v) for v in (72.5, 80.0, 79.96, None, 0)] == ["72.5", "80", "80", "—", "0"]
    assert [pdf.duration_text(v) for v in (None, 30, 720, 3900)] == ["—", "30 sec", "12 min", "1 h 5 min"]
    assert pdf.when(None) == "—"
    moment = datetime(2026, 11, 5, 8, 0, tzinfo=dt_timezone.utc)
    local = timezone.localtime(moment)                    # reports use the server's time zone, whatever it is set to
    assert pdf.when(moment.isoformat()) == f"{local.day} Nov 2026"
    assert pdf.when(moment.isoformat(), with_time=True) == f"{local.day} Nov 2026, {local:%H:%M}"


def test_score_colours_follow_the_app_lines():
    assert [pdf.tone(v) for v in (59.9, 60, 74.9, 75, None)] == [pdf.BAD, pdf.WARN, pdf.WARN, pdf.GOOD, pdf.MUTED]


# --- access ----------------------------------------------------------------------

@pytest.mark.parametrize("url", [BASE + "sessions/1/pdf/", SUMMARY, BASE + "recruiter/candidates/1/pdf/", CSV])
def test_signed_out_is_401(api, url):
    assert api.get(url).status_code == 401


@pytest.mark.parametrize("url", [SUMMARY, BASE + "recruiter/candidates/1/pdf/", CSV])
def test_the_wrong_role_is_403(make_user, auth_client, url):
    roles = {SUMMARY: ["recruiter", "admin"], CSV: ["candidate", "admin"]}.get(url, ["candidate", "admin"])
    for role in roles:
        assert auth_client(make_user(f"{role}@example.com", role=role)).get(url).status_code == 403


def test_an_admin_cannot_download_an_interview_report(make_user, auth_client, full_interview):
    assert auth_client(make_user("admin@example.com", role="admin")).get(f"{BASE}sessions/{full_interview}/pdf/").status_code == 404


# --- interview report: the candidate ---------------------------------------------

def test_the_candidate_gets_a_pdf_with_everything_on_their_results_page(me, auth_client, full_interview):
    response = auth_client(me).get(f"{BASE}sessions/{full_interview}/pdf/")
    assert response.status_code == 200 and response["Content-Type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")
    assert re.fullmatch(rf'attachment; filename="SmartHire-interview-{full_interview}-\d{{4}}-\d{{2}}-\d{{2}}\.pdf"', response["Content-Disposition"])
    assert response["Cache-Control"] == "no-store" and response["X-Content-Type-Options"] == "nosniff"

    text, pages = pdf_text(response.content)
    score = Score.objects.get(session_id=full_interview)
    assert pages >= 1
    for expected in ("Interview report", "Backend engineer", "Amandeep Singh (amandeep@example.com)", "Overall score", f"{pdf.score_text(score.overall_score)} / 100",
                     "2 of 3", "1 skipped", "14 min", "Question by question", "Speech and presence", "Written feedback", AI_FEEDBACK["summary"],
                     "End each answer with a number.", "STAR method"):
        assert expected in text, expected
    for part in ("Communication", "Confidence", "Technical relevance", "Professionalism"):
        assert part in text
    assert "Skipped" in text and "Answered" in text
    assert "Confidential: prepared for Amandeep Singh" in text


def test_every_question_appears(me, auth_client, full_interview):
    text = text_of(auth_client(me).get(f"{BASE}sessions/{full_interview}/pdf/"))
    from apps.interviews.models import Question
    for question in Question.objects.filter(session_id=full_interview):
        assert question.text.split()[0] in text


def test_the_candidates_own_download_is_not_audited(me, auth_client, full_interview):
    auth_client(me).get(f"{BASE}sessions/{full_interview}/pdf/")
    assert AuditLog.objects.count() == 0


# --- interview report: the recruiter ---------------------------------------------

def test_the_recruiter_gets_scores_but_not_the_coaching_or_what_was_said(boss, auth_client, full_interview):
    response = auth_client(boss).get(f"{BASE}sessions/{full_interview}/pdf/")
    text = text_of(response)
    assert "Overall score" in text and "Question by question" in text and "Speech and presence" in text
    assert "Amandeep Singh (amandeep@example.com)" in text
    assert "Confidential: prepared for the recruiter who owns this template" in text
    # coaching and words spoken stay with the candidate
    assert AI_FEEDBACK["summary"] not in text and "End each answer with a number." not in text and "STAR method" not in text
    assert "Written feedback is coaching for the candidate" in text
    assert SPOKEN.split(" because")[0][:40] not in text and "clarify the goal" not in text


def test_a_recruiter_download_is_audited(boss, auth_client, full_interview):
    auth_client(boss).get(f"{BASE}sessions/{full_interview}/pdf/")
    entry = AuditLog.objects.get()
    assert (entry.action, entry.target, entry.actor, entry.details) == ("report.interview_pdf", "amandeep@example.com", boss, {"session_id": full_interview})


def test_other_peoples_interviews_are_404_with_the_same_answer_as_missing_ones(make_user, auth_client, full_interview, template):
    missing = auth_client(make_user("x@example.com")).get(f"{BASE}sessions/99999/pdf/")
    other_candidate = auth_client(make_user("y@example.com")).get(f"{BASE}sessions/{full_interview}/pdf/")
    other_recruiter = auth_client(make_user("z@example.com", role="recruiter")).get(f"{BASE}sessions/{full_interview}/pdf/")
    assert missing.status_code == other_candidate.status_code == other_recruiter.status_code == 404
    assert missing.json() == other_candidate.json() == other_recruiter.json()


def test_a_recruiter_cannot_see_practice_interviews_without_their_template(boss, auth_client, full_interview):
    InterviewSession.objects.filter(pk=full_interview).update(template=None)
    assert auth_client(boss).get(f"{BASE}sessions/{full_interview}/pdf/").status_code == 404


def test_an_unfinished_interview_has_no_report(me, auth_client):
    session = make_scored(me, with_score=False, status="in_progress")
    response = auth_client(me).get(f"{BASE}sessions/{session.id}/pdf/")
    assert response.status_code == 400 and "not finished" in response.json()["detail"]


def test_a_finished_but_unscored_interview_says_what_to_do(me, auth_client):
    session = make_scored(me, with_score=False)
    response = auth_client(me).get(f"{BASE}sessions/{session.id}/pdf/")
    assert response.status_code == 400 and "no score yet" in response.json()["detail"]


# --- text that comes from users --------------------------------------------------

def test_names_and_titles_are_printed_as_typed_never_as_markup(make_user, auth_client, boss):
    eve = make_user("eve@example.com", first_name="<b>Eve</b>", last_name="& <script>")
    template = InterviewTemplate.objects.create(created_by=boss, title="<i>Backend</i> & more", interview_type="hr")
    session = make_scored(eve, 80, template=template)
    text = text_of(auth_client(eve).get(f"{BASE}sessions/{session.id}/pdf/"))
    assert "<b>Eve</b> & <script>" in text and "<i>Backend</i> & more" in text


def test_names_in_scripts_the_font_lacks_do_not_break_the_report(make_user, auth_client):
    person = make_user("naam@example.com", first_name="अमन", last_name="Łukasz")
    session = make_scored(person, 80)
    text = text_of(auth_client(person).get(f"{BASE}sessions/{session.id}/pdf/"))
    assert "??? Łukasz" in text


def test_a_part_that_could_not_be_measured_is_explained(me, auth_client):
    session = make_scored(me, 80, parts={"technical_relevance": None})
    Score.objects.filter(session=session).update(details={"complete": False, "missing": ["technical_relevance"], "per_answer": [], "questions_total": 0})
    text = text_of(auth_client(me).get(f"{BASE}sessions/{session.id}/pdf/"))
    assert "Could not be measured" in text and "Not measured: technical relevance" in text


# --- performance summary (the candidate) -----------------------------------------

def history(user, template=None, count=6, **kwargs):
    now = timezone.now()
    for i in range(count):
        make_scored(user, 50 + i * 6, template=template, interview_type="technical" if i % 2 else "hr", categories=["Python", "SQL"],
                    per_answer=[answer(1, 60), answer(2, 30)], ended=now - timedelta(days=count - i), parts={"confidence": 50}, **kwargs)


def test_the_candidate_summary_matches_their_analytics(me, auth_client):
    history(me)
    response = auth_client(me).get(SUMMARY)
    assert response.status_code == 200 and re.fullmatch(r'attachment; filename="SmartHire-performance-summary-[\d-]+\.pdf"', response["Content-Disposition"])
    text = text_of(response)
    for expected in ("Performance summary", "Amandeep Singh", "amandeep@example.com", "6 scored", "All interview types", "At a glance", "Scores over time", "Skills",
                     "Where to focus", "Tip:", "By interview type", "By question topic", "How to read this report", "Confidential: your own results"):
        assert expected in text, expected
    assert "Confidence" in text and "SQL" in text
    assert "+30" in text   # 50 -> 80 across the six interviews


def test_the_summary_only_has_their_own_interviews(me, make_user, auth_client):
    history(me, count=3)
    history(make_user("other@example.com"), count=5)
    assert "3 scored" in text_of(auth_client(me).get(SUMMARY))


def test_the_summary_type_filter(me, auth_client):
    history(me)
    text = text_of(auth_client(me).get(SUMMARY, {"type": "technical"}))
    assert "3 scored" in text and "Technical" in text
    assert auth_client(me).get(SUMMARY, {"type": "poetry"}).status_code == 400


def test_no_scored_interviews_means_no_summary(me, auth_client):
    response = auth_client(me).get(SUMMARY)
    assert response.status_code == 400 and "no scored interviews" in response.json()["detail"]


def test_a_long_history_still_makes_a_valid_report(me, auth_client):
    history(me, count=60)
    content = auth_client(me).get(SUMMARY).content
    text, pages = pdf_text(content)
    assert content.startswith(b"%PDF-") and pages >= 2 and "Showing" not in text
    assert text.count("Confidential: your own results") == pages  # the footer is on every page


# --- candidate report (the recruiter) --------------------------------------------

def test_the_recruiter_report_covers_only_their_templates_and_speaks_about_the_candidate(me, boss, template, auth_client, make_user):
    history(me, template=template, count=4)
    other = InterviewTemplate.objects.create(created_by=make_user("o@example.com", role="recruiter"), title="Other", interview_type="hr")
    history(me, template=other, count=5)
    history(me, template=None, count=2)
    response = auth_client(boss).get(f"{BASE}recruiter/candidates/{me.id}/pdf/")
    text = text_of(response)
    assert re.fullmatch(rf'attachment; filename="SmartHire-candidate-{me.id}-[\d-]+\.pdf"', response["Content-Disposition"])
    for expected in ("Candidate report", "Amandeep Singh", "4 scored", "on your templates", "Weak areas", "By template", "Backend engineer", "Confidential: for the recruiter"):
        assert expected in text, expected
    assert "Their recent" in text or "Their answers" in text
    assert "Your recent" not in text and "Tip:" not in text
    assert "Other" not in text   # the other recruiter's template is not mentioned anywhere


def test_a_recruiter_report_download_is_audited(me, boss, template, auth_client):
    history(me, template=template, count=2)
    auth_client(boss).get(f"{BASE}recruiter/candidates/{me.id}/pdf/", {"type": "hr"})
    entry = AuditLog.objects.get()
    assert (entry.action, entry.target, entry.actor, entry.details) == ("report.candidate_pdf", "amandeep@example.com", boss, {"type": "hr"})


def test_a_candidate_outside_the_recruiters_scope_is_404(me, boss, auth_client):
    history(me, template=None, count=3)
    assert auth_client(boss).get(f"{BASE}recruiter/candidates/{me.id}/pdf/").status_code == 404
    assert AuditLog.objects.count() == 0


def test_a_candidate_with_nothing_scored_has_no_report(me, boss, template, auth_client):
    InterviewSession.objects.create(candidate=me, template=template, interview_type="hr", status="in_progress")
    response = auth_client(boss).get(f"{BASE}recruiter/candidates/{me.id}/pdf/")
    assert response.status_code == 400 and "no scored interviews" in response.json()["detail"]
    assert AuditLog.objects.count() == 0


# --- CSV -------------------------------------------------------------------------

def rows_of(response):
    assert response.status_code == 200, response.content[:200]
    body = response.content.decode("utf-8")
    assert body.startswith("\ufeff")
    return list(csv.reader(io.StringIO(body[1:])))


def person(make_user, first, last="Test", email=None):
    return make_user(email or f"{first.lower()}@example.com", first_name=first, last_name=last)


def test_the_csv_lists_the_recruiters_candidates_best_first(make_user, boss, template, auth_client):
    ana, ben, cara = person(make_user, "Ana"), person(make_user, "Ben"), person(make_user, "Cara")
    make_scored(ana, 80, template=template)
    make_scored(ana, 60, template=template)
    make_scored(ben, 90, template=template)
    InterviewSession.objects.create(candidate=cara, template=template, interview_type="hr", status="in_progress")
    make_scored(person(make_user, "Eve"), 99)   # not on this recruiter's template
    response = auth_client(boss).get(CSV)
    assert response["Content-Type"] == "text/csv; charset=utf-8" and re.fullmatch(r'attachment; filename="SmartHire-candidates-[\d-]+\.csv"', response["Content-Disposition"])
    assert response["Cache-Control"] == "no-store"
    rows = rows_of(response)
    assert rows[0] == csv_export.HEADERS
    body = {r[1]: r for r in rows[1:]}
    assert [r[1] for r in rows[1:]] == ["ben@example.com", "ana@example.com", "cara@example.com"]
    assert body["ana@example.com"][:7] == ["Ana Test", "ana@example.com", "2", "2", "70.0", "80.0", "60.0"]
    assert body["ben@example.com"][7] == "Excellent"
    cara_row = dict(zip(csv_export.HEADERS, body["cara@example.com"]))   # started, but nothing scored yet
    assert (cara_row["Interviews started"], cara_row["Interviews scored"]) == ("1", "0")
    assert [cara_row[h] for h in ("Average score", "Best score", "Latest score", "Latest rating", "Trend points to", "Last interview")] == [""] * 6
    assert cara_row["Trend"] == "not enough data"


def test_the_csv_filters(make_user, boss, template, auth_client):
    hr = InterviewTemplate.objects.create(created_by=boss, title="HR", interview_type="behavioral")
    ana, ben = person(make_user, "Ana"), person(make_user, "Ben")
    make_scored(ana, 70, template=template)
    make_scored(ben, 70, template=hr, interview_type="behavioral")
    assert [r[0] for r in rows_of(auth_client(boss).get(CSV, {"q": "ben"}))[1:]] == ["Ben Test"]
    assert [r[0] for r in rows_of(auth_client(boss).get(CSV, {"type": "hr"}))[1:]] == ["Ana Test"]
    assert auth_client(boss).get(CSV, {"type": "poetry"}).status_code == 400


@pytest.mark.parametrize("name", ["=HYPERLINK(\"http://evil\")", "+1+1", "-2+3", "@SUM(A1)"])
def test_spreadsheet_formulas_in_names_are_defused(make_user, boss, template, auth_client, name):
    make_scored(make_user("evil@example.com", first_name=name, last_name=""), 70, template=template)
    assert rows_of(auth_client(boss).get(CSV))[1][0] == "'" + name


def test_commas_quotes_and_accents_survive(make_user, boss, template, auth_client):
    make_scored(make_user("q@example.com", first_name='Ann, "Annie"', last_name="Muñoz"), 70, template=template)
    assert rows_of(auth_client(boss).get(CSV))[1][0] == 'Ann, "Annie" Muñoz'


def test_every_candidate_is_included_across_pages_up_to_the_cap(make_user, boss, template, auth_client, monkeypatch):
    for index in range(5):
        make_scored(person(make_user, f"P{index}"), 60 + index, template=template)
    monkeypatch.setattr(rec, "MAX_LIMIT", 2)   # so the 5 candidates take 3 pages
    assert len(rows_of(auth_client(boss).get(CSV))) == 6
    monkeypatch.setattr(csv_export, "MAX_ROWS", 3)
    assert len(rows_of(auth_client(boss).get(CSV))) == 4


def test_a_csv_export_is_audited_with_the_row_count(make_user, boss, template, auth_client):
    for index in range(3):
        make_scored(person(make_user, f"P{index}"), 70, template=template)
    auth_client(boss).get(CSV)
    entry = AuditLog.objects.get()
    assert (entry.action, entry.actor, entry.details) == ("report.candidates_csv", boss, {"rows": 3})


def test_an_empty_list_is_just_the_header(boss, auth_client):
    assert rows_of(auth_client(boss).get(CSV)) == [csv_export.HEADERS]


# --- limits ----------------------------------------------------------------------

def test_downloads_are_rate_limited(me, auth_client, monkeypatch):
    history(me, count=2)
    monkeypatch.setattr(ReportThrottle, "THROTTLE_RATES", {"report_download": "3/hour"})
    client = auth_client(me)
    assert [client.get(SUMMARY).status_code for _ in range(4)] == [200, 200, 200, 429]
