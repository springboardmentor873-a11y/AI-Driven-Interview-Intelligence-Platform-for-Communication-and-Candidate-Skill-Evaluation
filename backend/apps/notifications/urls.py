from django.urls import path

from . import views

urlpatterns = [
    path("", views.NotificationListView.as_view(), name="notifications"),
    path("unread-count/", views.UnreadCountView.as_view(), name="notifications-unread-count"),
    path("read-all/", views.MarkAllReadView.as_view(), name="notifications-read-all"),
    path("preferences/", views.PreferencesView.as_view(), name="notifications-preferences"),
    path("unsubscribe/", views.UnsubscribeView.as_view(), name="notifications-unsubscribe"),
    path("<int:pk>/", views.NotificationDetailView.as_view(), name="notification-detail"),
    path("<int:pk>/read/", views.MarkReadView.as_view(), name="notification-read"),
]
