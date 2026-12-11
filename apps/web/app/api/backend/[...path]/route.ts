import { getAuth0Client, isAuth0Configured } from "@/lib/auth0";
import { NextRequest, NextResponse } from "next/server";

const allowedMethods: Record<string, string[]> = {
  "v1/identity": ["GET"],
  "v1/identity/guest": ["POST"],
  "v1/identity/link": ["POST"],
  "v1/identity/guest-session": ["DELETE"],
  "v1/profile": ["GET", "PATCH"],
};

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

async function proxyBackendRequest(
  request: NextRequest,
  context: RouteContext,
): Promise<Response> {
  const { path } = await context.params;
  const backendPath = path.join("/");
  const allowed = allowedMethods[backendPath];
  if (!allowed || !allowed.includes(request.method)) {
    return NextResponse.json(
      { detail: { code: "not_found", message: "Backend route not found." } },
      { status: 404, headers: { "Cache-Control": "no-store" } },
    );
  }

  const backendUrl = process.env.SYNTAXLAND_API_URL;
  if (!backendUrl) {
    return NextResponse.json(
      { detail: { code: "backend_unavailable", message: "Backend is not configured." } },
      { status: 503, headers: { "Cache-Control": "no-store" } },
    );
  }

  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  const origin = request.headers.get("origin");
  const guestCookie = request.cookies.get("syntaxland_guest")?.value;
  if (contentType) headers.set("content-type", contentType);
  if (origin) headers.set("origin", origin);
  if (guestCookie) headers.set("cookie", `syntaxland_guest=${guestCookie}`);

  if (isAuth0Configured()) {
    const auth0 = getAuth0Client();
    const authSession = await auth0.getSession();
    if (authSession) {
      const audience = process.env.AUTH0_AUDIENCE;
      if (!audience) {
        return NextResponse.json(
          {
            detail: {
              code: "authentication_unavailable",
              message: "Auth0 API audience is not configured.",
            },
          },
          { status: 503, headers: { "Cache-Control": "no-store" } },
        );
      }

      try {
        const accessToken = await auth0.getAccessToken({ audience });
        headers.set("authorization", `Bearer ${accessToken.token}`);
      } catch {
        return NextResponse.json(
          {
            detail: {
              code: "auth_session_unavailable",
              message: "Your registered session needs to be renewed.",
            },
          },
          { status: 401, headers: { "Cache-Control": "no-store" } },
        );
      }
    }
  }

  let upstream: Response;
  try {
    upstream = await fetch(new URL(backendPath, backendUrl.endsWith("/") ? backendUrl : `${backendUrl}/`), {
      method: request.method,
      headers,
      body: request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer(),
      cache: "no-store",
    });
  } catch {
    return NextResponse.json(
      { detail: { code: "backend_unavailable", message: "Backend is temporarily unavailable." } },
      { status: 503, headers: { "Cache-Control": "no-store" } },
    );
  }

  const responseHeaders = new Headers({
    "Cache-Control": "no-store",
  });
  const upstreamContentType = upstream.headers.get("content-type");
  const setCookie = upstream.headers.get("set-cookie");
  if (upstreamContentType) responseHeaders.set("content-type", upstreamContentType);
  if (setCookie) responseHeaders.set("set-cookie", setCookie);
  return new Response(upstream.body, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export const GET = proxyBackendRequest;
export const POST = proxyBackendRequest;
export const PATCH = proxyBackendRequest;
export const DELETE = proxyBackendRequest;
