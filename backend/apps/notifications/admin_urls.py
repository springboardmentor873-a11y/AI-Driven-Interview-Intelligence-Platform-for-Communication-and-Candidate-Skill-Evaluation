from django.urls import path

from .admin_views import EmailStatusView, EmailTestView

urlpatterns = [
    path("settings/email/", EmailStatusView.as_view(), name="admin-email-status"),
    path("settings/email/test/", EmailTestView.as_view(), name="admin-email-test"),
]
