import { forward, forwardJson } from "@/app/api/_lib/backend";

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

export async function DELETE(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  return forward(`/api/characters/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}
