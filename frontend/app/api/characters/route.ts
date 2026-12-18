/** 角色列表转发：浏览器只请求同源 /api/characters，由这里转给后端。 */

import { forward, forwardJson } from "@/app/api/_lib/backend";

export async function GET() {
  return forward("/api/characters");
}

export async function POST(request: Request) {
  return forwardJson(request, "/api/characters", "POST");
}
