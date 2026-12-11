import asyncio
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWTError
from pydantic import BaseModel, ConfigDict

from app.core.settings import Settings, get_settings
from app.identity.errors import identity_error

bearer_scheme = HTTPBearer(auto_error=False)


class OIDCPrincipal(BaseModel):
    model_config = ConfigDict(frozen=True)

    issuer: str
    subject: str


class Auth0TokenVerifier:
    def __init__(self, issuer: str, audience: str) -> None:
        if not issuer.startswith("https://") or not audience:
            raise ValueError("Auth0 issuer and audience must be configured.")
        self.issuer = issuer
        self.audience = audience
        self.jwks_url = f"{issuer.rstrip('/')}/.well-known/jwks.json"

    def verify(self, token: str) -> OIDCPrincipal:
        try:
            signing_key = get_jwks_client(self.jwks_url).get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                options={"require": ["exp", "iss", "sub", "aud"]},
                leeway=30,
            )
            issuer = claims.get("iss")
            subject = claims.get("sub")
            if not isinstance(issuer, str) or not isinstance(subject, str) or not subject:
                raise PyJWTError("Required identity claims are missing.")
            return OIDCPrincipal(issuer=issuer, subject=subject)
        except PyJWKClientConnectionError as error:
            raise identity_error(
                "authentication_unavailable",
                "The authentication service is temporarily unavailable.",
                status_code=503,
            ) from error
        except (PyJWTError, ValueError, TypeError) as error:
            raise identity_error(
                "invalid_credentials",
                "Authentication credentials are invalid or expired.",
            ) from error


@lru_cache(maxsize=8)
def get_jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(
        jwks_url,
        lifespan=300,
        timeout=5,
        cooldown_duration=5,
    )


async def require_oidc_principal(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    settings: Annotated[Settings, Depends(get_settings)],
) -> OIDCPrincipal:
    if credentials is None:
        raise identity_error("authentication_required", "Authentication is required.")
    if not settings.auth0_issuer or not settings.auth0_audience:
        raise identity_error(
            "authentication_unavailable",
            "Registered authentication is not configured.",
            status_code=503,
        )
    try:
        verifier = Auth0TokenVerifier(settings.auth0_issuer, settings.auth0_audience)
    except ValueError as error:
        raise identity_error(
            "authentication_unavailable",
            "Registered authentication is not configured correctly.",
            status_code=503,
        ) from error
    return await asyncio.to_thread(verifier.verify, credentials.credentials)
