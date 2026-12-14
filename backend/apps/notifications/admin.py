from django.contrib import admin

from .models import Notification, NotificationPreference


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "kind", "title", "read_at", "email_status", "email_attempts")
    list_filter = ("kind", "email_status")
    search_fields = ("title", "user__email")


admin.site.register(NotificationPreference)
