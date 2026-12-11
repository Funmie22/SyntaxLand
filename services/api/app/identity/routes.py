import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

import structlog
from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import Settings, get_settings
from app.db.models import GuestSession, LearnerProfile, OIDCIdentity
from app.db.session import get_session
from app.identity.dependencies import (
    current_learner,
    hash_guest_token,
    profile_schema,
)
from app.identity.errors import identity_error
from app.identity.schemas import (
    AccountLinkResult,
    GuestSessionCreated,
    LearnerIdentityRead,
    LearnerProfileRead,
    LearnerProfileUpdate,
)
from app.identity.tokens import OIDCPrincipal, require_oidc_principal

router = APIRouter(prefix="/v1", tags=["learner identity"])
logger = structlog.get_logger("syntaxland.identity")
GUEST_COOKIE_NAME = "syntaxland_guest"
GUEST_COOKIE_PATH = "/api/backend"


async def require_trusted_origin(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    origin = request.headers.get("origin")
    if origin not in settings.web_origins:
        raise identity_error(
            "untrusted_origin",
            "This request origin is not allowed.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


def set_guest_cookie(
    response: Response,
    token: str,
    settings: Settings,
    expires_at: datetime,
) -> None:
    max_age = max(0, int((expires_at - datetime.now(UTC)).total_seconds()))
    response.set_cookie(
        key=GUEST_COOKIE_NAME,
        value=token,
        max_age=max_age,
        expires=expires_at,
        path=GUEST_COOKIE_PATH,
        secure=settings.app_env.lower() not in {"development", "local", "test"},
        httponly=True,
        samesite="lax",
    )


def clear_guest_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=GUEST_COOKIE_NAME,
        path=GUEST_COOKIE_PATH,
        secure=settings.app_env.lower() not in {"development", "local", "test"},
        httponly=True,
        samesite="lax",
    )


@router.post(
    "/identity/guest",
    response_model=GuestSessionCreated,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_trusted_origin)],
)
async def create_guest_identity(
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> GuestSessionCreated:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(days=settings.guest_session_ttl_days)
    profile = LearnerProfile(
        display_name="Nova",
        avatar_id="Maya",
        zyfo_personality_id="The Hype Friend",
        account_status="guest",
    )
    async with session.begin():
        session.add(profile)
        await session.flush()
        session.add(
            GuestSession(
                learner_id=profile.id,
                token_hash=hash_guest_token(token),
                expires_at=expires_at,
            )
        )
    set_guest_cookie(response, token, settings, expires_at)
    return GuestSessionCreated(
        learner_id=profile.id,
        profile=profile_schema(profile),
    )


@router.get("/identity", response_model=LearnerIdentityRead)
async def get_current_identity(
    response: Response,
    learner: Annotated[LearnerProfile, Depends(current_learner)],
) -> LearnerIdentityRead:
    response.headers["Cache-Control"] = "no-store"
    return LearnerIdentityRead(
        learner_id=learner.id,
        identity_type="registered" if learner.account_status == "registered" else "guest",
        profile=profile_schema(learner),
    )


@router.get("/profile", response_model=LearnerProfileRead)
async def get_profile(
    response: Response,
    learner: Annotated[LearnerProfile, Depends(current_learner)],
) -> LearnerProfileRead:
    response.headers["Cache-Control"] = "no-store"
    return profile_schema(learner)


@router.patch(
    "/profile",
    response_model=LearnerProfileRead,
    dependencies=[Depends(require_trusted_origin)],
)
async def update_profile(
    update: LearnerProfileUpdate,
    learner: Annotated[LearnerProfile, Depends(current_learner)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LearnerProfileRead:
    values = update.model_dump(exclude_unset=True)
    if not values or any(value is None for value in values.values()):
        raise identity_error(
            "invalid_profile",
            "At least one valid profile preference is required.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
    if "display_name" in values:
        learner.display_name = str(values["display_name"])
    if "avatar" in values:
        learner.avatar_id = str(values["avatar"])
    if "zyfo_personality" in values:
        learner.zyfo_personality_id = str(values["zyfo_personality"])
    learner.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(learner)
    return profile_schema(learner)


@router.post(
    "/identity/link",
    response_model=AccountLinkResult,
    dependencies=[Depends(require_trusted_origin)],
)
async def link_guest_identity(
    response: Response,
    principal: Annotated[OIDCPrincipal, Depends(require_oidc_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    guest_token: Annotated[str | None, Cookie(alias=GUEST_COOKIE_NAME)] = None,
) -> AccountLinkResult:
    if not guest_token:
        raise identity_error(
            "guest_session_required",
            "A valid learner session is required to link this account.",
        )

    now = datetime.now(UTC)
    linked = False
    try:
        async with session.begin():
            guest_result = await session.execute(
                select(GuestSession)
                .where(GuestSession.token_hash == hash_guest_token(guest_token))
                .with_for_update()
            )
            guest_session = guest_result.scalar_one_or_none()
            if guest_session is None:
                raise identity_error(
                    "guest_session_invalid",
                    "The learner session is invalid or expired.",
                )

            profile = await session.get(
                LearnerProfile,
                guest_session.learner_id,
                with_for_update=True,
            )
            if profile is None:
                raise identity_error(
                    "guest_session_invalid",
                    "The learner session is invalid or expired.",
                )

            identity_result = await session.execute(
                select(OIDCIdentity).where(
                    OIDCIdentity.issuer == principal.issuer,
                    OIDCIdentity.subject == principal.subject,
                )
            )
            identity = identity_result.scalar_one_or_none()
            if identity is not None:
                if identity.learner_id != profile.id:
                    raise identity_error(
                        "identity_already_linked",
                        "This account is already linked to a different learner.",
                        status_code=status.HTTP_409_CONFLICT,
                    )
                if profile.account_status == "registered":
                    clear_guest_cookie(response, settings)
                    return AccountLinkResult(
                        linked=False,
                        profile=profile_schema(profile),
                    )

            if (
                guest_session.revoked_at is not None
                or guest_session.expires_at <= now
                or profile.account_status != "guest"
            ):
                raise identity_error(
                    "guest_session_invalid",
                    "The learner session is invalid or expired.",
                )

            if identity is None:
                session.add(
                    OIDCIdentity(
                        learner_id=profile.id,
                        issuer=principal.issuer,
                        subject=principal.subject,
                    )
                )
            profile.account_status = "registered"
            profile.updated_at = now
            guest_session.revoked_at = now
            linked = True
        await session.refresh(profile)
        clear_guest_cookie(response, settings)
    except IntegrityError as error:
        await session.rollback()
        logger.info("identity_link_conflict")
        raise identity_error(
            "identity_already_linked",
            "This account is already linked to a different learner.",
            status_code=status.HTTP_409_CONFLICT,
        ) from error

    return AccountLinkResult(
        linked=linked,
        profile=profile_schema(profile),
    )


@router.delete(
    "/identity/guest-session",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_trusted_origin)],
)
async def revoke_guest_session(
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    guest_token: Annotated[str | None, Cookie(alias=GUEST_COOKIE_NAME)] = None,
) -> Response:
    response.status_code = status.HTTP_204_NO_CONTENT
    if guest_token:
        result = await session.execute(
            select(GuestSession).where(
                GuestSession.token_hash == hash_guest_token(guest_token),
                GuestSession.revoked_at.is_(None),
            )
        )
        guest_session = result.scalar_one_or_none()
        if guest_session is not None:
            guest_session.revoked_at = datetime.now(UTC)
            await session.commit()
    clear_guest_cookie(response, settings)
    return response
