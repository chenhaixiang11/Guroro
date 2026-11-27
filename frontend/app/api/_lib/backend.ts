/** 服务端转发工具：浏览器只访问同源 /api/*，后端地址仅服务端可见。 */

const BACKEND_BASE_URL =
  process.env.BACKEND_BASE_URL ?? "http://127.0.0.1:8000";

export async function forward(
  path: string,
  init?: RequestInit,
): Promise<Response> {
  try {
    const response = await fetch(`${BACKEND_BASE_URL}${path}`, {
      cache: "no-store",
      ...init,
    });

    if (response.status === 204) {
      return new Response(null, { status: 204 });
    }

    const body = await response.text();
    return new Response(body, {
      status: response.status,
      headers: { "content-type": "application/json; charset=utf-8" },
    });
  } catch {
    return Response.json(
      { detail: "无法连接后端服务，请确认后端已在 8000 端口启动" },
      { status: 502 },
    );
  }
}

export async function forwardJson(
  request: Request,
  path: string,
  method: "POST" | "PATCH",
): Promise<Response> {
  const body = await request.text();
  return forward(path, {
    method,
    headers: { "content-type": "application/json" },
    body,
  });
}
