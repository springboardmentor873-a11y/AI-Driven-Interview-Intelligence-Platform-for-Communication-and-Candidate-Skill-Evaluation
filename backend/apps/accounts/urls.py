from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AdminUserDetailView,
    AdminUserListView,
    EmailOrUsernameTokenObtainPairView,
    GoogleOAuthView,
    ProfileView,
    RegisterView,
    ResumeDetailView,
    ResumeDownloadView,
    ResumeListCreateView,
    ResumeSkillsView,
)


urlpatterns = [
    path(
        "register/",
        RegisterView.as_view(),
        name="register",
    ),
    path(
        "login/",
        EmailOrUsernameTokenObtainPairView.as_view(),
        name="login",
    ),
    path(
        "token/refresh/",
        TokenRefreshView.as_view(),
        name="token-refresh",
    ),
    path(
        "profile/",
        ProfileView.as_view(),
        name="profile",
    ),
    path(
        "oauth/google/",
        GoogleOAuthView.as_view(),
        name="google-oauth",
    ),
    path(
        "admin/users/",
        AdminUserListView.as_view(),
        name="admin-users",
    ),
    path(
        "admin/users/<int:pk>/",
        AdminUserDetailView.as_view(),
        name="admin-user-detail",
    ),
    path(
        "resumes/",
        ResumeListCreateView.as_view(),
        name="resume-list-create",
    ),
    path(
        "resumes/<int:pk>/download/",
        ResumeDownloadView.as_view(),
        name="resume-download",
    ),
    path(
        "resumes/<int:pk>/extract-skills/",
        ResumeSkillsView.as_view(),
        name="resume-extract-skills",
    ),
    path(
        "resumes/<int:pk>/",
        ResumeDetailView.as_view(),
        name="resume-detail",
    ),
]