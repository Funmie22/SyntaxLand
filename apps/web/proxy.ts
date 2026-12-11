import { getAuth0Client, isAuth0Configured } from "@/lib/auth0";
import { NextResponse } from "next/server";

export async function proxy(request: Request) {
  if (!isAuth0Configured()) {
    if (new URL(request.url).pathname.startsWith("/auth/")) {
      return new NextResponse("Auth0 is not configured for this deployment.", {
        status: 503,
        headers: { "Cache-Control": "no-store" },
      });
    }
    return NextResponse.next();
  }

  return getAuth0Client().middleware(request);
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|sitemap.xml|robots.txt).*)",
  ],
};
