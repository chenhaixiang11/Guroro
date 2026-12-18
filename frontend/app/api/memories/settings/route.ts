import { forward, forwardJson } from "@/app/api/_lib/backend";

function backendPath(request: Request) {
  return `/api/memories/settings${new URL(request.url).search}`;
}

export async function GET(request: Request) {
  return forward(backendPath(request));
}

export async function PATCH(request: Request) {
  return forwardJson(request, backendPath(request), "PATCH");
}
