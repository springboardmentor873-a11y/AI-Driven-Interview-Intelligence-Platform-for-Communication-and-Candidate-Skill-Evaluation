import uuid
from datetime import datetime

from pydantic import BaseModel

from app.users.models import User


class UserRead(BaseModel):
    """Public view of a user. Never includes password hashes or token material."""

    id: uuid.UUID
    email: str
    full_name: str
    status: str
    email_verified: bool
    roles: list[str]
    auth_provider: str = "local"
    avatar_url: str | None = None
    recruiter_approval_requested: bool = False
    recruiter_requested_at: datetime | None = None
    created_at: datetime

    @classmethod
    def from_user(cls, user: User) -> "UserRead":
        roles = sorted(r.name for r in user.roles)
        is_recruiter = "recruiter" in roles
        return cls(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            status=user.status,
            email_verified=user.email_verified_at is not None,
            roles=roles,
            auth_provider=getattr(user, "auth_provider", "local") or "local",
            avatar_url=getattr(user, "avatar_url", None),
            recruiter_approval_requested=bool(
                getattr(user, "recruiter_approval_requested", False) and not is_recruiter
            ),
            recruiter_requested_at=getattr(user, "recruiter_requested_at", None)
            if not is_recruiter
            else None,
            created_at=user.created_at,
        )
