import { type NextRequest } from "next/server";
import { updateSession } from "@/lib/supabase/middleware";

export async function middleware(request: NextRequest) {
  return await updateSession(request);
}

export const config = {
  matcher: [
    // Refresh auth cookie + protect dashboard routes; skip static assets and public mock surveys
    "/((?!_next/static|_next/image|favicon.ico|mock-survey|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)",
  ],
};
