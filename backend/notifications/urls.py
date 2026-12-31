from django.urls import path
from .views import (
    NotificationListView,
    NotificationMarkReadView,
    NotificationMarkAllReadView,
    InterviewReminderListCreateView,
    InterviewReminderDetailView,
)

urlpatterns = [
    path('', NotificationListView.as_view(), name='notification-list'),
    path('<int:pk>/read/', NotificationMarkReadView.as_view(), name='notification-mark-read'),
    path('read-all/', NotificationMarkAllReadView.as_view(), name='notification-mark-all-read'),
    path('reminders/', InterviewReminderListCreateView.as_view(), name='reminder-list-create'),
    path('reminders/<int:pk>/', InterviewReminderDetailView.as_view(), name='reminder-detail'),
]
