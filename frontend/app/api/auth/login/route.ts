/** 登录转发：浏览器只请求同源 /api/auth/login，由这里转给后端。 */

import { forwardJson } from "@/app/api/_lib/backend";

export async function POST(request: Request) {
  return forwardJson(request, "/api/auth/login", "POST");
}
