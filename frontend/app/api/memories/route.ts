import { forward, forwardJson } from "@/app/api/_lib/backend";

export async function GET(request: Request) {
  const search = new URL(request.url).search;
  return forward(`/api/memories${search}`);
}

export async function POST(request: Request) {
  return forwardJson(request, "/api/memories", "POST");
}

export async function DELETE(request: Request) {
  const search = new URL(request.url).search;
  return forward(`/api/memories${search}`, { method: "DELETE" });
}
