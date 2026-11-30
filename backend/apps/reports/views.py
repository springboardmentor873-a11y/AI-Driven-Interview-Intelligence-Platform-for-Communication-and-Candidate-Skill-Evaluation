from django.http import HttpResponse
from django.utils import timezone
from rest_framework.exceptions import NotFound, ParseError
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.accounts.permissions import IsCandidate, IsRecruiter
from apps.analytics import recruiter, services
from apps.interviews.models import InterviewSession, InterviewType
from apps.system import audit

from . import csv_export, interview_report, performance_report


class ReportThrottle(UserRateThrottle):
    """Making a PDF takes a little work, so each user gets a generous but limited number an hour."""

    scope = "report_download"


def _type(request):
    value = request.query_params.get("type") or None
    if value and value not in InterviewType.values:
        raise ParseError("Choose hr, technical, behavioral or aptitude.")
    return value


def _file(content, content_type, filename):
    """A download. `no-store` keeps people's results out of shared caches and the browser's disk cache."""
    response = HttpResponse(content, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _stamp():
    return timezone.localdate().isoformat()


class InterviewReportView(APIView):
    """PDF report of one finished interview. For the candidate who took it, or the recruiter who owns its template."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ReportThrottle]

    def get(self, request, session_id):
        user = request.user
        session = InterviewSession.objects.select_related("candidate", "template", "resume", "score", "feedback").filter(pk=session_id).first()
        audience = None
        if session and user.role == "candidate" and session.candidate_id == user.id:
            audience = "candidate"
        elif session and user.role == "recruiter" and session.template_id and session.template.created_by_id == user.id:
            audience = "recruiter"
        if audience is None:
            raise NotFound("Interview not found.")  # the same answer whether it does not exist or is not yours
        if session.status != InterviewSession.Status.COMPLETED:
            raise ParseError("This interview is not finished yet.")
        if getattr(session, "score", None) is None or session.score.overall_score is None:
            raise ParseError("This interview has no score yet. Open its results first so it can be scored.")
        content = interview_report.build(session, audience)
        if audience == "recruiter":
            audit.record(user, "report.interview_pdf", session.candidate.email, {"session_id": session.id})
        return _file(content, "application/pdf", f"SmartHire-interview-{session.id}-{_stamp()}.pdf")


class CandidateSummaryView(APIView):
    """The signed-in candidate's performance summary as a PDF. Optional ?type=."""

    permission_classes = [IsCandidate]
    throttle_classes = [ReportThrottle]

    def get(self, request):
        data = services.candidate_analytics(request.user, _type(request))
        if not data["has_data"]:
            raise ParseError("There are no scored interviews to report yet.")
        user = request.user
        name = recruiter.display_name(user.first_name, user.last_name, user.email)
        content = performance_report.build(data, audience="candidate", name=name, email=user.email, joined=user.date_joined)
        return _file(content, "application/pdf", f"SmartHire-performance-summary-{_stamp()}.pdf")


class RecruiterCandidateReportView(APIView):
    """A candidate's report as a PDF, limited to interviews on the recruiter's templates. Optional ?type=."""

    permission_classes = [IsRecruiter]
    throttle_classes = [ReportThrottle]

    def get(self, request, candidate_id):
        data = recruiter.candidate_report(request.user, candidate_id, _type(request))  # 404 when out of scope
        if not data["has_data"]:
            raise ParseError("There are no scored interviews to report yet.")
        who = data["candidate"]
        content = performance_report.build(data, audience="recruiter", name=who["name"], email=who["email"], joined=who["joined"])
        audit.record(request.user, "report.candidate_pdf", who["email"], {"type": data["filter"]["interview_type"] or ""})
        return _file(content, "application/pdf", f"SmartHire-candidate-{candidate_id}-{_stamp()}.pdf")


class RecruiterCandidatesCsvView(APIView):
    """The recruiter's candidates as a CSV file. Optional ?type= and ?q=."""

    permission_classes = [IsRecruiter]
    throttle_classes = [ReportThrottle]

    def get(self, request):
        search = (request.query_params.get("q") or "").strip()[:100]
        content, count = csv_export.build(request.user, interview_type=_type(request), search=search)
        audit.record(request.user, "report.candidates_csv", "candidate list", {"rows": count})
        return _file(content, "text/csv; charset=utf-8", f"SmartHire-candidates-{_stamp()}.csv")
