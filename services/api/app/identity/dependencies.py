import hashlib
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Cookie, Depends
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import Settings, get_settings
from app.db.models import GuestSession, LearnerProfile, OIDCIdentity
from app.db.session import get_session
from app.identity.errors import identity_error
from app.identity.schemas import LearnerProfileRead
from app.identity.tokens import (
    OIDCPrincipal,
    bearer_scheme,
    require_oidc_principal,
)

DatabaseSession = Annotated[AsyncSession, Depends(get_session)]


def hash_guest_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def profile_schema(profile: LearnerProfile) -> LearnerProfileRead:
    return LearnerProfileRead(
        learner_id=profile.id,
        display_name=profile.display_name,
        avatar=profile.avatar_id,
        zyfo_personality=profile.zyfo_personality_id,
        account_status=profile.account_status,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


async def find_guest_profile(
    session: AsyncSession,
    token: str | None,
) -> LearnerProfile:
    if not token:
        raise identity_error(
            "guest_session_required",
            "A valid learner session is required.",
        )
    token_hash = hash_guest_token(token)
    now = datetime.now(UTC)
    result = await session.execute(
        select(LearnerProfile)
        .join(GuestSession, GuestSession.learner_id == LearnerProfile.id)
        .where(
            GuestSession.token_hash == token_hash,
            GuestSession.revoked_at.is_(None),
            GuestSession.expires_at > now,
            LearnerProfile.account_status == "guest",
        )
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise identity_error(
            "guest_session_invalid",
            "The learner session is invalid or expired.",
        )
    return profile


async def resolve_registered_profile(
    session: AsyncSession,
    principal: OIDCPrincipal,
) -> LearnerProfile:
    try:
        async with session.begin():
            identity_result = await session.execute(
                select(OIDCIdentity).where(
                    OIDCIdentity.issuer == principal.issuer,
                    OIDCIdentity.subject == principal.subject,
                )
            )
            identity = identity_result.scalar_one_or_none()
            if identity is not None:
                profile = await session.get(LearnerProfile, identity.learner_id)
                if profile is None:
                    raise identity_error(
                        "identity_unavailable",
                        "The learner profile could not be resolved.",
                        status_code=503,
                    )
                return profile

            profile = LearnerProfile(
                display_name="Nova",
                avatar_id="Maya",
                zyfo_personality_id="The Hype Friend",
                account_status="registered",
            )
            session.add(profile)
            await session.flush()
            session.add(
                OIDCIdentity(
                    learner_id=profile.id,
                    issuer=principal.issuer,
                    subject=principal.subject,
                )
            )
            await session.flush()
            return profile
    except IntegrityError:
        await session.rollback()
        identity_result = await session.execute(
            select(OIDCIdentity).where(
                OIDCIdentity.issuer == principal.issuer,
                OIDCIdentity.subject == principal.subject,
            )
        )
        identity = identity_result.scalar_one_or_none()
        if identity is None:
            raise
        profile = await session.get(LearnerProfile, identity.learner_id)
        if profile is None:
            raise identity_error(
                "identity_unavailable",
                "The learner profile could not be resolved.",
                status_code=503,
            ) from None
        return profile


async def _optional_oidc_principal(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    settings: Annotated[Settings, Depends(get_settings)],
) -> OIDCPrincipal | None:
    if credentials is None:
        return None
    return await require_oidc_principal(credentials, settings)


async def current_learner(
    session: DatabaseSession,
    principal: Annotated[OIDCPrincipal | None, Depends(_optional_oidc_principal)],
    guest_token: Annotated[str | None, Cookie(alias="syntaxland_guest")] = None,
) -> LearnerProfile:
    if principal is not None:
        return await resolve_registered_profile(session, principal)
    return await find_guest_profile(
        session,
        guest_token,
    )
