"""Public runtime configuration endpoint (never exposes secrets)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.core.config import Settings, get_settings

router = APIRouter(prefix="/config", tags=["config"])


class PublicConfigResponse(BaseModel):
    app_name: str
    google_auth_enabled: bool
    google_client_id: str | None = None
    demo_mode: bool = False
    registration_mode: Literal["open", "invite_only", "closed"] = "open"
    registration_restricted: bool = False
    invite_code_required: bool = False
    registration_open: bool = True
    email_delivery_configured: bool = False


@router.get(
    "/public",
    response_model=PublicConfigResponse,
    summary="Get non-secret public runtime UI configuration",
)
async def get_public_config(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> PublicConfigResponse:
    google_cid = settings.google_client_id.strip()
    email_sender = getattr(request.app.state, "email_sender", None)
    if settings.email_provider != "auto" or settings.email_configured:
        email_configured = settings.email_configured
    else:
        email_configured = bool(email_sender and email_sender.is_configured)
    reg_mode = settings.resolved_registration_mode
    invite_required = reg_mode == "invite_only"
    registration_open = reg_mode == "open" or (
        reg_mode == "invite_only" and settings.has_demo_invite_code
    )
    return PublicConfigResponse(
        app_name=settings.app_name,
        google_auth_enabled=bool(google_cid),
        google_client_id=google_cid or None,
        demo_mode=settings.demo_mode,
        registration_mode=reg_mode,
        registration_restricted=bool(settings.demo_allowed_email_list or reg_mode != "open"),
        invite_code_required=invite_required,
        registration_open=registration_open,
        email_delivery_configured=email_configured,
    )
