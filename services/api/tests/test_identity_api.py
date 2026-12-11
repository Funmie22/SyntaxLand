import asyncio
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import GuestSession, LearnerProfile, OIDCIdentity
from app.db.session import get_session
from app.identity.dependencies import (
    _optional_oidc_principal,
    hash_guest_token,
    resolve_registered_profile,
)
from app.identity.schemas import AccountLinkResult
from app.identity.tokens import OIDCPrincipal, require_oidc_principal
from app.main import app

ORIGIN = "http://localhost:3000"


@pytest.mark.asyncio
async def test_guest_creation_and_resolution(
    client: AsyncClient, test_session: AsyncSession
) -> None:
    response = await client.post("/v1/identity/guest", headers={"Origin": ORIGIN})

    assert response.status_code == 201
    data = response.json()
    assert data["identity_type"] == "guest"
    assert data["profile"]["avatar"] == "Maya"
    assert data["profile"]["zyfo_personality"] == "The Hype Friend"
    assert "token" not in response.text

    token = response.cookies.get("syntaxland_guest")
    assert token
    cookie_header = response.headers["set-cookie"]
    assert "HttpOnly" in cookie_header
    assert "SameSite=lax" in cookie_header
    assert "Path=/api/backend" in cookie_header
    stored_hash = await test_session.scalar(select(GuestSession.token_hash))
    assert stored_hash == hash_guest_token(token)
    assert stored_hash != token

    identity = await client.get(
        "/v1/identity",
        headers={"Cookie": f"syntaxland_guest={token}"},
    )
    assert identity.status_code == 200
    assert identity.headers["cache-control"] == "no-store"
    assert identity.json()["learner_id"] == data["learner_id"]


@pytest.mark.asyncio
async def test_guest_creation_rejects_untrusted_origin(client: AsyncClient) -> None:
    response = await client.post(
        "/v1/identity/guest",
        headers={"Origin": "https://untrusted.example"},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "untrusted_origin"


@pytest.mark.asyncio
async def test_registered_identity_is_resolved_from_verified_principal(
    client: AsyncClient,
) -> None:
    principal = OIDCPrincipal(issuer="https://syntaxland.example/", subject="auth0|registered")
    app.dependency_overrides[_optional_oidc_principal] = lambda: principal

    response = await client.get("/v1/identity")

    assert response.status_code == 200
    assert response.json()["identity_type"] == "registered"
    assert response.json()["profile"]["account_status"] == "registered"
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
async def test_invalid_expired_and_revoked_guest_sessions(
    client: AsyncClient,
    test_session: AsyncSession,
) -> None:
    invalid = await client.get(
        "/v1/identity",
        headers={"Cookie": "syntaxland_guest=invalid-credential"},
    )
    assert invalid.status_code == 401

    created = await client.post("/v1/identity/guest", headers={"Origin": ORIGIN})
    token = created.cookies.get("syntaxland_guest")
    assert token
    session = await test_session.scalar(select(GuestSession))
    assert session is not None
    session.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await test_session.commit()
    expired = await client.get(
        "/v1/identity",
        headers={"Cookie": f"syntaxland_guest={token}"},
    )
    assert expired.status_code == 401

    created_again = await client.post("/v1/identity/guest", headers={"Origin": ORIGIN})
    revoked_token = created_again.cookies.get("syntaxland_guest")
    assert revoked_token
    revoked = await client.delete(
        "/v1/identity/guest-session",
        headers={"Origin": ORIGIN, "Cookie": f"syntaxland_guest={revoked_token}"},
    )
    assert revoked.status_code == 204
    after_revoke = await client.get(
        "/v1/identity",
        headers={"Cookie": f"syntaxland_guest={revoked_token}"},
    )
    assert after_revoke.status_code == 401


@pytest.mark.asyncio
async def test_profile_allowlists_and_learner_isolation(client: AsyncClient) -> None:
    first = await client.post("/v1/identity/guest", headers={"Origin": ORIGIN})
    first_token = first.cookies.get("syntaxland_guest")
    assert first_token
    first_id = first.json()["learner_id"]

    updated = await client.patch(
        "/v1/profile",
        headers={"Origin": ORIGIN, "Cookie": f"syntaxland_guest={first_token}"},
        json={
            "display_name": "  Ada  ",
            "avatar": "Malik",
            "zyfo_personality": "The Cozy Companion",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["display_name"] == "Ada"
    assert updated.json()["avatar"] == "Malik"
    assert updated.json()["zyfo_personality"] == "The Cozy Companion"

    invalid_avatar = await client.patch(
        "/v1/profile",
        headers={"Origin": ORIGIN, "Cookie": f"syntaxland_guest={first_token}"},
        json={"avatar": "Unapproved"},
    )
    assert invalid_avatar.status_code == 422
    invalid_personality = await client.patch(
        "/v1/profile",
        headers={"Origin": ORIGIN, "Cookie": f"syntaxland_guest={first_token}"},
        json={"zyfo_personality": "Another"},
    )
    assert invalid_personality.status_code == 422

    second = await client.post("/v1/identity/guest", headers={"Origin": ORIGIN})
    second_token = second.cookies.get("syntaxland_guest")
    assert second_token
    second_profile = await client.get(
        "/v1/profile",
        headers={"Cookie": f"syntaxland_guest={second_token}"},
    )
    assert second_profile.headers["cache-control"] == "no-store"
    assert second.json()["learner_id"] != first_id
    assert second_profile.json()["display_name"] == "Nova"
    assert second_profile.json()["avatar"] == "Maya"
    assert second_profile.json()["zyfo_personality"] == "The Hype Friend"


@pytest.mark.asyncio
async def test_account_link_preserves_profile_and_is_idempotent(
    client: AsyncClient,
    test_session: AsyncSession,
) -> None:
    principal = OIDCPrincipal(issuer="https://syntaxland.example/", subject="auth0|learner-1")
    app.dependency_overrides[require_oidc_principal] = lambda: principal

    created = await client.post("/v1/identity/guest", headers={"Origin": ORIGIN})
    guest_token = created.cookies.get("syntaxland_guest")
    assert guest_token
    learner_id = created.json()["learner_id"]
    await client.patch(
        "/v1/profile",
        headers={"Origin": ORIGIN, "Cookie": f"syntaxland_guest={guest_token}"},
        json={"display_name": "River", "avatar": "Chloe"},
    )

    linked = await client.post(
        "/v1/identity/link",
        headers={"Origin": ORIGIN, "Cookie": f"syntaxland_guest={guest_token}"},
    )
    assert linked.status_code == 200
    assert linked.json()["linked"] is True
    assert linked.json()["profile"]["learner_id"] == learner_id
    assert linked.json()["profile"]["display_name"] == "River"
    assert linked.json()["profile"]["avatar"] == "Chloe"
    assert linked.json()["profile"]["account_status"] == "registered"

    repeated = await client.post(
        "/v1/identity/link",
        headers={"Origin": ORIGIN, "Cookie": f"syntaxland_guest={guest_token}"},
    )
    assert repeated.status_code == 200
    assert repeated.json()["linked"] is False
    assert str(await test_session.scalar(select(LearnerProfile.id))) == learner_id
    identity = await test_session.scalar(select(OIDCIdentity))
    assert identity is not None
    assert identity.issuer == principal.issuer
    assert identity.subject == principal.subject


@pytest.mark.asyncio
async def test_link_conflict_rolls_back_guest_changes(
    client: AsyncClient,
    test_session: AsyncSession,
) -> None:
    principal = OIDCPrincipal(issuer="https://syntaxland.example/", subject="auth0|existing")
    app.dependency_overrides[require_oidc_principal] = lambda: principal
    first = await client.post("/v1/identity/guest", headers={"Origin": ORIGIN})
    first_token = first.cookies.get("syntaxland_guest")
    assert first_token
    assert (
        await client.post(
            "/v1/identity/link",
            headers={"Origin": ORIGIN, "Cookie": f"syntaxland_guest={first_token}"},
        )
    ).status_code == 200

    second = await client.post("/v1/identity/guest", headers={"Origin": ORIGIN})
    second_id = second.json()["learner_id"]
    second_token = second.cookies.get("syntaxland_guest")
    assert second_token
    conflict = await client.post(
        "/v1/identity/link",
        headers={"Origin": ORIGIN, "Cookie": f"syntaxland_guest={second_token}"},
    )
    assert conflict.status_code == 409

    profile = await test_session.get(LearnerProfile, second_id)
    assert profile is not None
    assert profile.account_status == "guest"
    guest_session_result = await test_session.execute(
        select(GuestSession).where(
            GuestSession.token_hash == hash_guest_token(second_token),
        )
    )
    guest_session = guest_session_result.scalar_one_or_none()
    assert guest_session is not None
    assert guest_session.revoked_at is None


@pytest.mark.asyncio
async def test_link_requires_guest_ownership(client: AsyncClient) -> None:
    principal = OIDCPrincipal(issuer="https://syntaxland.example/", subject="auth0|learner")
    app.dependency_overrides[require_oidc_principal] = lambda: principal

    response = await client.post(
        "/v1/identity/link",
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_concurrent_link_requests_are_idempotent(
    test_session: AsyncSession,
) -> None:
    principal = OIDCPrincipal(issuer="https://syntaxland.example/", subject="auth0|parallel")
    app.dependency_overrides[require_oidc_principal] = lambda: principal
    assert test_session.bind is not None
    session_factory = async_sessionmaker(test_session.bind, expire_on_commit=False)

    async def override_session() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as guest_client:
            created = await guest_client.post(
                "/v1/identity/guest",
                headers={"Origin": ORIGIN},
            )
        guest_token = created.cookies.get("syntaxland_guest")
        assert guest_token

        async def link_once() -> bool:
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as link_client:
                response = await link_client.post(
                    "/v1/identity/link",
                    headers={"Origin": ORIGIN, "Cookie": f"syntaxland_guest={guest_token}"},
                )
            assert response.status_code == 200
            return AccountLinkResult.model_validate(response.json()).linked

        results = await asyncio.gather(link_once(), link_once())
        assert sorted(results) == [False, True]
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_parallel_guests_cannot_claim_one_registered_identity(
    test_session: AsyncSession,
) -> None:
    principal = OIDCPrincipal(issuer="https://syntaxland.example/", subject="auth0|contended")
    app.dependency_overrides[require_oidc_principal] = lambda: principal
    assert test_session.bind is not None
    session_factory = async_sessionmaker(test_session.bind, expire_on_commit=False)

    async def override_session() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as guest_client:
            first = await guest_client.post("/v1/identity/guest", headers={"Origin": ORIGIN})
            second = await guest_client.post("/v1/identity/guest", headers={"Origin": ORIGIN})
        first_token = first.cookies.get("syntaxland_guest")
        second_token = second.cookies.get("syntaxland_guest")
        assert first_token and second_token and first_token != second_token

        async def link(token: str) -> int:
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as link_client:
                response = await link_client.post(
                    "/v1/identity/link",
                    headers={
                        "Origin": ORIGIN,
                        "Cookie": f"syntaxland_guest={token}",
                    },
                )
                return response.status_code

        statuses = await asyncio.gather(link(first_token), link(second_token))
        assert sorted(statuses) == [200, 409]
        assert await test_session.scalar(select(func.count()).select_from(OIDCIdentity)) == 1
        assert (
            await test_session.scalar(
                select(func.count())
                .select_from(LearnerProfile)
                .where(LearnerProfile.account_status == "registered")
            )
            == 1
        )
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_same_subject_from_different_issuers_is_distinct(
    test_session: AsyncSession,
) -> None:
    subject = "shared|subject"
    first = await resolve_registered_profile(
        test_session,
        OIDCPrincipal(issuer="https://tenant-a.example/", subject=subject),
    )
    second = await resolve_registered_profile(
        test_session,
        OIDCPrincipal(issuer="https://tenant-b.example/", subject=subject),
    )

    assert first.id != second.id
    assert await test_session.scalar(select(func.count()).select_from(OIDCIdentity)) == 2
