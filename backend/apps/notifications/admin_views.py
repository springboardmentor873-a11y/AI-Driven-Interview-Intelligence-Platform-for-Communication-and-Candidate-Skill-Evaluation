from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.system import audit

from . import delivery


class EmailStatusView(APIView):
    """How email is set up and how sending is going. The password is never shown; the account is masked."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(delivery.overview())


class EmailTestThrottle(UserRateThrottle):
    scope = "email_test"


class EmailTestView(APIView):
    """POST to send one real email to the signed-in admin's own address, to check the mail settings."""

    permission_classes = [IsAdmin]
    throttle_classes = [EmailTestThrottle]

    def post(self, request):
        result = delivery.send_test_email(request.user)
        audit.record(request.user, "settings.email_tested", "Email settings", {"ok": result["ok"], "error_kind": result.get("error_kind", "")})
        return Response(result)
