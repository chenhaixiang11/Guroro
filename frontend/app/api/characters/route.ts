/** 角色列表转发：浏览器只请求同源 /api/characters，由这里转给后端。 */

const BACKEND_BASE_URL =
  process.env.BACKEND_BASE_URL ?? "http://127.0.0.1:8000";

export async function GET() {
  try {
    const response = await fetch(`${BACKEND_BASE_URL}/api/characters`, {
      cache: "no-store",
    });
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
