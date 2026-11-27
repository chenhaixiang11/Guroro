import { forwardJson } from "@/app/api/_lib/backend";

export async function PATCH(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  return forwardJson(
    request,
    `/api/characters/${encodeURIComponent(id)}`,
    "PATCH",
  );
}
