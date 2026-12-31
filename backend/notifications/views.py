from django.utils import timezone
from rest_framework import serializers, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from users.permissions import IsCandidate
from .models import Notification, InterviewReminder
from .services import notify_user


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'title', 'message', 'category', 'link', 'is_read', 'email_dispatched', 'created_at']


class InterviewReminderSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterviewReminder
        fields = ['id', 'target_role', 'interview_type', 'scheduled_at', 'notes', 'email_sent', 'is_completed', 'created_at']
        read_only_fields = ['id', 'email_sent', 'created_at']


class NotificationListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        items = Notification.objects.filter(user=request.user)[:30]
        unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
        return Response({
            "unread_count": unread_count,
            "notifications": NotificationSerializer(items, many=True).data,
        }, status=status.HTTP_200_OK)


class NotificationMarkReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            notif = Notification.objects.get(pk=pk, user=request.user)
        except Notification.DoesNotExist:
            return Response({"detail": "Notification not found."}, status=status.HTTP_404_NOT_FOUND)
        notif.is_read = True
        notif.save(update_fields=['is_read'])
        return Response(NotificationSerializer(notif).data, status=status.HTTP_200_OK)


class NotificationMarkAllReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({"message": "All notifications marked as read."}, status=status.HTTP_200_OK)


class InterviewReminderListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCandidate]

    def get(self, request):
        reminders = InterviewReminder.objects.filter(candidate=request.user)
        return Response(InterviewReminderSerializer(reminders, many=True).data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = InterviewReminderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reminder = serializer.save(candidate=request.user)

        sched_str = reminder.scheduled_at.astimezone(timezone.get_current_timezone()).strftime('%Y-%m-%d %H:%M %Z')
        notif = notify_user(
            user=request.user,
            title=f"Interview Reminder Scheduled: {reminder.target_role}",
            message=f"You scheduled a {reminder.interview_type} mock interview for {sched_str}. Notes: {reminder.notes or 'N/A'}",
            category='reminder',
            link='/interview/setup',
            send_email=True,
        )
        reminder.email_sent = notif.email_dispatched
        reminder.save(update_fields=['email_sent'])

        return Response(InterviewReminderSerializer(reminder).data, status=status.HTTP_201_CREATED)


class InterviewReminderDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCandidate]

    def patch(self, request, pk):
        try:
            reminder = InterviewReminder.objects.get(pk=pk, candidate=request.user)
        except InterviewReminder.DoesNotExist:
            return Response({"detail": "Reminder not found."}, status=status.HTTP_404_NOT_FOUND)
        if 'is_completed' in request.data:
            reminder.is_completed = bool(request.data['is_completed'])
            reminder.save(update_fields=['is_completed'])
        return Response(InterviewReminderSerializer(reminder).data, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        try:
            reminder = InterviewReminder.objects.get(pk=pk, candidate=request.user)
        except InterviewReminder.DoesNotExist:
            return Response({"detail": "Reminder not found."}, status=status.HTTP_404_NOT_FOUND)
        reminder.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
