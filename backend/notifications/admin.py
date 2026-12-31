from django.contrib import admin
from .models import Notification, InterviewReminder


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'category', 'title', 'is_read', 'email_dispatched', 'created_at')
    list_filter = ('category', 'is_read', 'created_at')
    search_fields = ('user__username', 'title', 'message')


@admin.register(InterviewReminder)
class InterviewReminderAdmin(admin.ModelAdmin):
    list_display = ('id', 'candidate', 'target_role', 'interview_type', 'scheduled_at', 'is_completed')
    list_filter = ('interview_type', 'is_completed')
    search_fields = ('candidate__username', 'target_role')
