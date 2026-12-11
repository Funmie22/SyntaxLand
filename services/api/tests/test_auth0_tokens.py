from datetime import UTC, datetime, timedelta
from typing import Any, NoReturn

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError

import app.identity.tokens as token_module
from app.identity.tokens import Auth0TokenVerifier

ISSUER = "https://syntaxland.auth0.example/"
AUDIENCE = "https://api.syntaxland.example"


def build_keypair() -> tuple[Any, Any, dict[str, Any]]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(public_key, as_dict=True)
    jwk.update({"kid": "test-key", "use": "sig", "alg": "RS256"})
    return private_key, public_key, jwk


def issue_token(
    private_key: Any,
    *,
    issuer: str = ISSUER,
    audience: str = AUDIENCE,
    expires_at: datetime | None = None,
    kid: str = "test-key",
) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "iss": issuer,
            "sub": "auth0|learner",
            "aud": audience,
            "iat": now,
            "exp": expires_at or now + timedelta(minutes=5),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": kid},
    )


class LocalJwksClient(PyJWKClient):
    def __init__(self, jwk: dict[str, Any]) -> None:
        super().__init__(
            "https://local.invalid/.well-known/jwks.json",
            cache_keys=True,
            cooldown_duration=0,
        )
        self.document = {"keys": [jwk]}

    def fetch_data(self) -> dict[str, Any]:
        return self.document


@pytest.fixture
def keypair() -> tuple[Any, Any, dict[str, Any]]:
    return build_keypair()


def patch_jwks(monkeypatch: pytest.MonkeyPatch, client: PyJWKClient) -> None:
    monkeypatch.setattr(token_module, "get_jwks_client", lambda _: client)


def test_valid_auth0_access_token(monkeypatch: pytest.MonkeyPatch, keypair: Any) -> None:
    private_key, _, jwk = keypair
    patch_jwks(monkeypatch, LocalJwksClient(jwk))

    principal = Auth0TokenVerifier(ISSUER, AUDIENCE).verify(issue_token(private_key))

    assert principal.issuer == ISSUER
    assert principal.subject == "auth0|learner"


@pytest.mark.parametrize(
    ("claims", "expected_status"),
    [
        ({"issuer": "https://wrong.example/"}, 401),
        ({"audience": "https://wrong-api.example"}, 401),
        ({"expires_at": datetime.now(UTC) - timedelta(minutes=1)}, 401),
    ],
)
def test_auth0_claim_validation(
    monkeypatch: pytest.MonkeyPatch,
    keypair: Any,
    claims: dict[str, Any],
    expected_status: int,
) -> None:
    private_key, _, jwk = keypair
    patch_jwks(monkeypatch, LocalJwksClient(jwk))
    token = issue_token(
        private_key,
        issuer=claims.get("issuer", ISSUER),
        audience=claims.get("audience", AUDIENCE),
        expires_at=claims.get("expires_at"),
    )

    with pytest.raises(HTTPException) as error:
        Auth0TokenVerifier(ISSUER, AUDIENCE).verify(token)

    assert error.value.status_code == expected_status


def test_invalid_signature_is_rejected(monkeypatch: pytest.MonkeyPatch, keypair: Any) -> None:
    _, _, jwk = keypair
    other_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    patch_jwks(monkeypatch, LocalJwksClient(jwk))
    token = issue_token(other_private_key)

    with pytest.raises(HTTPException) as error:
        Auth0TokenVerifier(ISSUER, AUDIENCE).verify(token)

    assert error.value.status_code == 401


def test_unknown_key_is_rejected_and_rotated_key_refreshes(
    monkeypatch: pytest.MonkeyPatch,
    keypair: Any,
) -> None:
    first_private, _, first_jwk = keypair
    rotated_private, _, rotated_jwk = build_keypair()
    rotated_jwk["kid"] = "rotated-key"
    client = LocalJwksClient(first_jwk)
    patch_jwks(monkeypatch, client)
    verifier = Auth0TokenVerifier(ISSUER, AUDIENCE)

    assert verifier.verify(issue_token(first_private)).subject == "auth0|learner"
    unknown = issue_token(rotated_private, kid="rotated-key")
    with pytest.raises(HTTPException):
        verifier.verify(unknown)

    client.document = {"keys": [rotated_jwk]}
    assert verifier.verify(unknown).subject == "auth0|learner"


def test_jwks_outage_is_reported_as_authentication_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class UnavailableJwksClient(PyJWKClient):
        def __init__(self) -> None:
            super().__init__("https://local.invalid/.well-known/jwks.json")

        def get_signing_key_from_jwt(self, _: str | bytes) -> NoReturn:
            raise PyJWKClientConnectionError("offline")

    patch_jwks(monkeypatch, UnavailableJwksClient())

    with pytest.raises(HTTPException) as error:
        Auth0TokenVerifier(ISSUER, AUDIENCE).verify("token")

    assert error.value.status_code == 503
