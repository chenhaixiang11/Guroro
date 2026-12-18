/** 当前用户转发：Authorization 由 forward 自动透传。 */

import { forward, forwardJson } from "@/app/api/_lib/backend";

export async function GET() {
  return forward("/api/auth/me");
}

export async function PATCH(request: Request) {
  return forwardJson(request, "/api/auth/me", "PATCH");
}
