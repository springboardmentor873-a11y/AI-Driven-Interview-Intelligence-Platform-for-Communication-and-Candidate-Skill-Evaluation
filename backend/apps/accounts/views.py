from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import FileResponse
from django.shortcuts import get_object_or_404
import httpx
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.ai_services import AIServiceError, AIServiceUnavailable

from .models import Resume
from .permissions import IsCandidate, IsPlatformAdmin
from .serializers import (
    AdminCreateRecruiterSerializer,
    RegisterSerializer,
    ResumeSerializer,
    UserProfileSerializer,
)
from .services import ResumeParseError, extract_skills_for_resume

User = get_user_model()


class EmailOrUsernameTokenObtainPairView(TokenObtainPairView):
    """Allow JWT login with either username or email address."""

    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        data = request.data.copy()
        identifier = str(data.get("username") or data.get("email") or "").strip()
        if "@" in identifier:
            matched = User.objects.filter(email__iexact=identifier).first()
            if matched is not None:
                data["username"] = matched.username
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=200)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_scope = "register"


class LogoutView(APIView):
    """Blacklist the submitted refresh token on logout. Note: existing short-lived access tokens expire naturally."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        refresh_token = str(request.data.get("refresh") or "").strip()
        if not refresh_token:
            raise ValidationError({"refresh": "Refresh token is required to log out."})
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except TokenError as exc:
            raise ValidationError({"refresh": f"Invalid or expired refresh token: {exc}"}) from exc
        return Response({"detail": "Successfully logged out."}, status=205)


class ProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user)

        return Response(serializer.data)

    def patch(self, request):
        user = request.user
        for field in ("first_name", "last_name", "email"):
            if field in request.data:
                setattr(user, field, str(request.data[field] or "").strip())
        user.save(update_fields=["first_name", "last_name", "email"])
        return Response(UserProfileSerializer(user).data)


class GoogleOAuthView(APIView):
    """Optional Google OAuth2 ID-token login when GOOGLE_OAUTH_CLIENT_ID is configured."""

    permission_classes = [permissions.AllowAny]
    throttle_scope = "login"

    def get(self, request):
        client_id = getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "")
        return Response({"configured": bool(client_id), "client_id": client_id})

    def post(self, request):
        client_id = getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "")
        if not client_id:
            return Response(
                {
                    "detail": (
                        "Google OAuth2 login is not configured on this server. "
                        "Set GOOGLE_OAUTH_CLIENT_ID in backend/.env to enable it."
                    )
                },
                status=501,
            )
        id_token = str(request.data.get("id_token") or "").strip()
        if not id_token:
            raise ValidationError({"id_token": "Google id_token is required."})
        try:
            res = httpx.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": id_token},
                timeout=10,
            )
            res.raise_for_status()
            payload = res.json()
        except Exception as exc:
            raise ValidationError({"id_token": f"Could not verify Google token: {exc}"})

        if payload.get("aud") != client_id:
            raise ValidationError({"id_token": "Google token audience mismatch."})
        email = str(payload.get("email") or "").strip().lower()
        if not email or payload.get("email_verified") not in (True, "true"):
            raise ValidationError({"id_token": "Verified Google email is required."})

        user, _created = User.objects.get_or_create(
            email=email,
            defaults={
                "username": email.split("@")[0][:30],
                "first_name": str(payload.get("given_name") or "")[:150],
                "last_name": str(payload.get("family_name") or "")[:150],
                "role": User.Role.CANDIDATE,
            },
        )
        refresh = RefreshToken.for_user(user)
        return Response({"access": str(refresh.access_token), "refresh": str(refresh)})


class AdminUserListView(APIView):
    permission_classes = [IsPlatformAdmin]
    throttle_scope = "sensitive"

    def get(self, request):
        users = User.objects.all().order_by("-date_joined")[:100]
        return Response(
            [
                {
                    "id": u.id,
                    "username": u.username,
                    "email": u.email,
                    "first_name": u.first_name,
                    "last_name": u.last_name,
                    "role": u.role,
                    "is_active": u.is_active,
                    "date_joined": u.date_joined,
                }
                for u in users
            ]
        )

    def post(self, request):
        serializer = AdminCreateRecruiterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        recruiter = serializer.save()
        from apps.interviews.models import ActivityLog
        ActivityLog.objects.create(
            actor=request.user,
            action="admin_recruiter_created",
            target=f"user:{recruiter.id}",
            details=f"username={recruiter.username}, role={recruiter.role}",
        )
        try:
            from apps.interviews.notification_service import notify_admin_event

            notify_admin_event(
                title=f"New recruiter account created: {recruiter.username}",
                message=f"Admin {request.user.username} created recruiter account '{recruiter.username}'.",
            )
        except Exception:
            pass
        return Response(
            {
                "id": recruiter.id,
                "username": recruiter.username,
                "email": recruiter.email,
                "first_name": recruiter.first_name,
                "last_name": recruiter.last_name,
                "role": recruiter.role,
                "is_active": recruiter.is_active,
                "date_joined": recruiter.date_joined,
            },
            status=201,
        )


class AdminUserDetailView(APIView):
    permission_classes = [IsPlatformAdmin]

    def patch(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        if target.pk == request.user.pk:
            raise ValidationError("You cannot modify your own admin role or active status.")
        if "role" in request.data:
            role = str(request.data["role"]).upper()
            if role not in {User.Role.CANDIDATE, User.Role.RECRUITER, User.Role.ADMIN}:
                raise ValidationError({"role": "Invalid user role."})
            target.role = role
        if "is_active" in request.data:
            target.is_active = bool(request.data["is_active"])
        target.save()
        from apps.interviews.models import ActivityLog
        ActivityLog.objects.create(
            actor=request.user,
            action="admin_user_updated",
            target=f"user:{target.id}",
            details=f"role={target.role}, is_active={target.is_active}",
        )
        return Response(
            {
                "id": target.id,
                "username": target.username,
                "email": target.email,
                "role": target.role,
                "is_active": target.is_active,
            }
        )


class ResumeListCreateView(generics.ListCreateAPIView):
    serializer_class = ResumeSerializer
    permission_classes = [IsCandidate]

    def get_queryset(self):
        return Resume.objects.filter(owner=self.request.user).order_by(
            "-uploaded_at"
        )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class ResumeDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = ResumeSerializer
    permission_classes = [IsCandidate]

    def get_queryset(self):
        return Resume.objects.filter(owner=self.request.user)


class ResumeDownloadView(APIView):
    permission_classes = [IsCandidate]

    def get(self, request, pk):
        resume = get_object_or_404(
            Resume,
            pk=pk,
            owner=request.user,
        )
        return FileResponse(
            resume.file.open("rb"),
            as_attachment=True,
        )


class ResumeSkillsView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request, pk):
        resume = get_object_or_404(
            Resume,
            pk=pk,
            owner=request.user,
        )
        ai_consent = request.data.get("ai_consent") is True
        try:
            extract_skills_for_resume(
                resume,
                local_only=not ai_consent,
            )
        except ResumeParseError as exc:
            raise ValidationError({"file": str(exc)}) from exc
        except AIServiceError as exc:
            raise AIServiceUnavailable(str(exc)) from exc

        return Response(ResumeSerializer(resume).data)