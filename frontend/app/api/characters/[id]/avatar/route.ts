/** 角色头像转发：按二进制透传，保留后端返回的 Content-Type。 */

import { currentAuthorization } from "@/app/api/_lib/backend";

const BACKEND_BASE_URL =
  process.env.BACKEND_BASE_URL ?? "http://127.0.0.1:8000";

export async function GET(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  const search = new URL(request.url).search;
  const authorization = await currentAuthorization();
  const headers = new Headers();
  if (authorization) {
    headers.set("authorization", authorization);
  }
  try {
    const response = await fetch(
      `${BACKEND_BASE_URL}/api/characters/${encodeURIComponent(id)}/avatar${search}`,
      { cache: "no-store", headers },
    );
    if (!response.ok) {
      return Response.json(
        { detail: "头像不存在" },
        { status: response.status },
      );
    }
    return new Response(await response.arrayBuffer(), {
      status: 200,
      headers: {
        "content-type":
          response.headers.get("content-type") ?? "application/octet-stream",
        "cache-control": "no-store",
      },
    });
  } catch {
    return Response.json(
      { detail: "无法连接后端服务，请确认后端已在 8000 端口启动" },
      { status: 502 },
    );
  }
}
