from django.urls import path

from . import views

urlpatterns = [
    path("sessions/<int:session_id>/pdf/", views.InterviewReportView.as_view(), name="report-interview"),
    path("candidate/summary/pdf/", views.CandidateSummaryView.as_view(), name="report-candidate-summary"),
    path("recruiter/candidates/<int:candidate_id>/pdf/", views.RecruiterCandidateReportView.as_view(), name="report-recruiter-candidate"),
    path("recruiter/candidates.csv", views.RecruiterCandidatesCsvView.as_view(), name="report-recruiter-csv"),
]
