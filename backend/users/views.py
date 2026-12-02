import os
import json
import urllib.request
import urllib.parse
import urllib.error
from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from .models import User
from .serializers import (
    RegisterSerializer,
    UserSerializer,
    ChangePasswordSerializer,
    GoogleOAuthSerializer,
)
from .permissions import IsCandidate, IsRecruiter, IsAdmin


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response(
                {"error": "Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response(
                {"message": "Logout successful."},
                status=status.HTTP_205_RESET_CONTENT
            )
        except TokenError:
            return Response(
                {"error": "Invalid or expired refresh token."},
                status=status.HTTP_400_BAD_REQUEST
            )


class CandidateDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCandidate]

    def get(self, request):
        return Response({
            "message": "Welcome to Candidate Dashboard!",
            "role": request.user.role
        })


class RecruiterDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsRecruiter]

    def get(self, request):
        return Response({
            "message": "Welcome to Recruiter Dashboard!",
            "role": request.user.role
        })


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = request.user
        old_password = serializer.validated_data['old_password']
        new_password = serializer.validated_data['new_password']

        if not user.check_password(old_password):
            return Response(
                {"error": "Current password is incorrect."},
                status=status.HTTP_400_BAD_REQUEST
            )

        user.set_password(new_password)
        user.save(update_fields=['password'])
        return Response({"message": "Password updated successfully."}, status=status.HTTP_200_OK)


class GoogleOAuthConfigView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        client_id = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "").strip()
        return Response({
            "google_enabled": bool(client_id),
            "client_id": client_id,
        }, status=status.HTTP_200_OK)


def _verify_google_oauth_token(id_token=None, access_token=None):
    """
    Verifies a Google OAuth2 id_token or access_token against Google's official OAuth2 endpoints.
    Returns verified user profile dict { email, given_name, family_name, aud } or None.
    """
    if id_token:
        url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"id_token": id_token})
    elif access_token:
        url = "https://www.googleapis.com/oauth2/v3/userinfo?" + urllib.parse.urlencode({"access_token": access_token})
    else:
        return None

    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=8) as resp:
        if resp.status != 200:
            return None
        payload = json.loads(resp.read().decode("utf-8"))

    email = (payload.get("email") or "").strip().lower()
    email_verified = str(payload.get("email_verified", True)).lower() in ("true", "1")
    if not email or not email_verified:
        return None

    configured_cid = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "").strip()
    if configured_cid and id_token and payload.get("aud") and payload.get("aud") != configured_cid:
        return None

    return payload


class GoogleOAuthLoginView(APIView):
    """
    OAuth2 Login endpoint: verifies Google id_token or access_token, provisions/fetches User,
    and returns SimpleJWT access + refresh tokens.
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = GoogleOAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        id_token = serializer.validated_data.get('id_token')
        access_token = serializer.validated_data.get('access_token')
        role = serializer.validated_data.get('role', 'candidate')

        try:
            google_profile = _verify_google_oauth_token(id_token=id_token, access_token=access_token)
        except Exception as e:
            return Response(
                {"error": f"Failed to verify Google OAuth2 token: {str(e)}"},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if not google_profile:
            return Response(
                {"error": "Invalid or unverified Google OAuth2 token."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        email = google_profile["email"].strip().lower()
        user = User.objects.filter(email__iexact=email).first()
        if not user:
            base_username = email.split("@")[0][:24] or "user"
            username = base_username
            suffix = 1
            while User.objects.filter(username=username).exists():
                username = f"{base_username}_{suffix}"
                suffix += 1
            user = User.objects.create_user(
                username=username,
                email=email,
                password=None,
                role=role,
                first_name=google_profile.get("given_name", ""),
                last_name=google_profile.get("family_name", ""),
            )

        refresh = RefreshToken.for_user(user)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSerializer(user).data,
        }, status=status.HTTP_200_OK)
