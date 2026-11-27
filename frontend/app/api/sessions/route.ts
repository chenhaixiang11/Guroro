import { forward, forwardJson } from "@/app/api/_lib/backend";

export async function GET() {
  return forward("/api/sessions");
}

export async function POST(request: Request) {
  return forwardJson(request, "/api/sessions", "POST");
}
