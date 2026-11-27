import { forwardJson } from "@/app/api/_lib/backend";

export async function POST(request: Request) {
  return forwardJson(request, "/api/chat", "POST");
}
