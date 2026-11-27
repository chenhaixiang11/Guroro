import { forward } from "@/app/api/_lib/backend";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  return forward(`/api/sessions/${encodeURIComponent(id)}/messages`);
}
