from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import (
    RegisterView,
    MeView,
    LogoutView,
    ChangePasswordView,
    GoogleOAuthConfigView,
    GoogleOAuthLoginView,
    CandidateDashboardView,
    RecruiterDashboardView,
    RecruiterAnalyticsView,
    AdminOverviewView,
    AdminUserUpdateView,
)

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', TokenObtainPairView.as_view(), name='login'),
    path('oauth/google/config/', GoogleOAuthConfigView.as_view(), name='google_oauth_config'),
    path('oauth/google/', GoogleOAuthLoginView.as_view(), name='google_oauth_login'),
    path('refresh/', TokenRefreshView.as_view(), name='refresh'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('me/', MeView.as_view(), name='me'),
    path('change-password/', ChangePasswordView.as_view(), name='change_password'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('candidate/dashboard/', CandidateDashboardView.as_view(), name='candidate_dashboard'),
    path('recruiter/dashboard/', RecruiterDashboardView.as_view(), name='recruiter_dashboard'),
    path('recruiter/analytics/', RecruiterAnalyticsView.as_view(), name='recruiter_analytics'),
    path('admin/overview/', AdminOverviewView.as_view(), name='admin_overview'),
    path('admin/users/<int:pk>/', AdminUserUpdateView.as_view(), name='admin_user_update'),
]