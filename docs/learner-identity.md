# Learner Identity and Profile Setup

## Architecture

- The FastAPI API is authoritative for learner profiles.
- Guest credentials are 256-bit random values set only as a host-only, `Path=/api/backend`, `HttpOnly`, `SameSite=Lax` cookie. The database stores only their SHA-256 digest.
- Guest sessions use a fixed expiry (30 days by default), with no rolling renewal or rotation; they can be revoked server-side. A stolen bearer credential remains replayable until expiry or revocation.
- Auth0 is the registered login provider. The official `@auth0/nextjs-auth0` v4 SDK handles the Next.js 16 OIDC session, callback, PKCE/state and encrypted session cookies.
- Next.js server routes act as a same-origin BFF. Access tokens are obtained server-side and sent only to FastAPI as bearer tokens; they are not exposed to browser JavaScript.
- FastAPI validates RS256 access tokens against its configured issuer, audience, expiry and trusted JWKS. JWKS key rotation triggers a refresh for a previously unknown key ID.
- A guest-to-account link uses the guest session row lock and a unique `(issuer, subject)` constraint. A registered identity already attached to another learner returns `409` without merging or changing either learner.
- Profile choices are restricted to the approved seven avatars and four Zyfo personalities.

The official integration references are the [Auth0 Next.js quickstart](https://auth0.com/docs/quickstart/webapp/nextjs) and the [Auth0 Next.js SDK repository](https://github.com/auth0/nextjs-auth0). The quickstart currently documents SDK v4 with Next.js 16's `proxy.ts` convention.

## Environment configuration

Copy `apps/web/.env.example` to `apps/web/.env.local` and `services/api/.env.example` to `services/api/.env`. Obtain values from the SyntaxLand Auth0 tenant and API configuration; do not use placeholder values as credentials.

### Next.js (`apps/web/.env.local`)

- `AUTH0_DOMAIN`: Auth0 tenant domain, without a scheme.
- `AUTH0_CLIENT_ID`: Regular Web Application client ID.
- `AUTH0_CLIENT_SECRET`: Regular Web Application client secret; server-side only.
- `AUTH0_SECRET`: 32-byte random secret encoded as 64 hex characters, used to encrypt SDK cookies.
- `APP_BASE_URL`: canonical web origin, e.g. the developer's configured local URL.
- `AUTH0_AUDIENCE`: identifier of the Auth0 API resource accepted by FastAPI.
- `SYNTAXLAND_API_URL`: private/server-side FastAPI base URL; never prefix it with `NEXT_PUBLIC_`.

The Auth0 Dashboard must register the exact web origin's `/auth/callback` callback URL and logout URL. Configure an Auth0 API with the chosen audience and enable the required API access for the Regular Web Application.

### FastAPI (`services/api/.env`)

- `AUTH0_ISSUER`: exact issuer claim from Auth0 access tokens, normally the tenant's HTTPS issuer ending in `/`.
- `AUTH0_AUDIENCE`: the same API identifier as the Next.js setting.
- `WEB_ORIGINS`: JSON array of exact trusted web origins, including scheme and port.
- `GUEST_SESSION_TTL_DAYS`: guest credential lifetime (1–365 days).
- `DATABASE_URL`: application PostgreSQL connection.

Never log Auth0 tokens, guest credentials, client secrets or full authentication headers.

## Local startup

From the repository root, start PostgreSQL with `docker compose -f infrastructure/compose/docker-compose.yml up -d postgres`. Then run `uv sync --group dev` and `uv run alembic upgrade head` in `services/api`, followed by `uv run uvicorn app.main:app --reload`. Start Next.js from `apps/web` with `npm run dev`.

## API v1

The browser uses the same-origin Next.js BFF at `/api/backend/v1/...`; it proxies only the identity/profile routes below. The FastAPI routes are versioned `/v1/...`.

| Method | Route | Authentication | Purpose |
|---|---|---|---|
| `POST` | `/v1/identity/guest` | Trusted `Origin` | Create guest profile and set the HttpOnly guest cookie. |
| `GET` | `/v1/identity` | Guest cookie or Auth0 bearer token | Resolve current learner; provision a registered learner on first valid Auth0 access token. |
| `GET` | `/v1/profile` | Guest cookie or Auth0 bearer token | Read the authoritative profile. |
| `PATCH` | `/v1/profile` | Guest cookie or Auth0 bearer token and trusted `Origin` | Update `display_name`, `avatar` and/or `zyfo_personality`. |
| `POST` | `/v1/identity/link` | Auth0 bearer token, guest cookie and trusted `Origin` | Link the current guest profile to the verified issuer+subject. |
| `DELETE` | `/v1/identity/guest-session` | Guest cookie and trusted `Origin` | Revoke the current guest session and clear its cookie. |

Profile update accepts only the approved avatar and personality values. Client-supplied learner IDs and account statuses are rejected.

## Browser session security

Guest and Auth0 cookies are `HttpOnly`, so scripts cannot read credential values. `SameSite=Lax`, exact Origin validation for state-changing guest/profile/link requests, and exact-origin CORS reduce CSRF exposure. The Next.js BFF prevents Auth0 access tokens and client secrets from reaching browser JavaScript.

HttpOnly does not stop an XSS payload from performing actions through the victim's browser. Keep rendering escaped, maintain dependency/security review, and deploy a restrictive Content Security Policy. Production deployments must use HTTPS so guest cookies are `Secure`; the configured web origin must exactly match the deployed site.

The Auth0 login route returns an explicit `503` until real tenant values are configured. No tenant, client ID, secret or callback has been fabricated.

Before public production deployment, apply edge-level rate limits to guest creation and account linking, and prevent direct API access from bypassing those limits. No application-level limiter is currently configured. The API does not infer a trusted client IP behind arbitrary proxies or persist IP addresses for this purpose; choose and validate the trusted edge/proxy configuration before launch.

## Existing profile data

The migration adds account status and timestamps without removing the foundation's legacy `external_subject` column. Existing rows with a bare subject are marked `legacy_unlinked` because their original issuer cannot be proven from that value. Existing null avatar/personality choices receive the approved defaults. No localStorage progression, XP or mastery is imported in this work package.

The old `syntaxland-progress` key is not deleted. Profile preferences are now loaded from and saved to FastAPI; localStorage remains only a temporary progression/UI cache pending the separate migration task.

The identity migration's downgrade refuses to proceed while learner profiles exist because dropping its identity metadata would be lossy. Use a forward migration to recover from production issues; take a verified backup before any manual downgrade.
