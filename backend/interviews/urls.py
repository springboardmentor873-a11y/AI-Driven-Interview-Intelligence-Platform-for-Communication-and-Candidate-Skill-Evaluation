from django.urls import path
from .views import (
    InterviewSessionListCreateView,
    InterviewSessionDetailView,
    SubmitQuestionAnswerView,
    TranscribeQuestionAudioView,
    SessionTelemetryView,
    UploadSessionRecordingView,
    CompleteSessionView,
    EvaluateSessionView,
    SessionEvaluationDetailView,
    InterviewTemplateListCreateView,
    InterviewTemplateDetailView,
    CandidateAnalyticsView,
    RecruiterSessionMonitorView,
)

urlpatterns = [
    path('sessions/', InterviewSessionListCreateView.as_view(), name='session-list-create'),
    path('sessions/<int:pk>/', InterviewSessionDetailView.as_view(), name='session-detail'),
    path('sessions/<int:session_pk>/questions/<int:question_pk>/answer/', SubmitQuestionAnswerView.as_view(), name='question-answer'),
    path('sessions/<int:session_pk>/questions/<int:question_pk>/transcribe/', TranscribeQuestionAudioView.as_view(), name='question-transcribe'),
    path('sessions/<int:pk>/telemetry/', SessionTelemetryView.as_view(), name='session-telemetry'),
    path('sessions/<int:pk>/recording/', UploadSessionRecordingView.as_view(), name='session-recording'),
    path('sessions/<int:pk>/complete/', CompleteSessionView.as_view(), name='session-complete'),
    path('sessions/<int:pk>/evaluate/', EvaluateSessionView.as_view(), name='session-evaluate'),
    path('sessions/<int:pk>/evaluation/', SessionEvaluationDetailView.as_view(), name='session-evaluation-detail'),
    path('templates/', InterviewTemplateListCreateView.as_view(), name='template-list-create'),
    path('templates/<int:pk>/', InterviewTemplateDetailView.as_view(), name='template-detail'),
    path('analytics/candidate/', CandidateAnalyticsView.as_view(), name='candidate-analytics'),
    path('monitor/', RecruiterSessionMonitorView.as_view(), name='recruiter-session-monitor'),
]
