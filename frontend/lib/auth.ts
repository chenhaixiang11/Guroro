/** 登录态工具：token 仅存放在浏览器 localStorage，不会进入 URL。 */

const TOKEN_KEY = "companion_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(TOKEN_KEY, token);
  } catch {
    // 隐私模式下可能写入失败，忽略即可
  }
}

export function clearToken(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    // 忽略清理失败
  }
}

/** 自动附带 Bearer token 的 fetch；无 token 时按普通请求发送。
 *
 * 默认遇到 401 视为登录失效：清除 token 并跳转登录页。
 * 需要自行处理 401 的场景（如改密时原密码错误）传 { authRedirect: false }。
 */
export async function authFetch(
  input: RequestInfo | URL,
  init?: RequestInit,
  options?: { authRedirect?: boolean },
): Promise<Response> {
  const token = getToken();
  const headers = new Headers(init?.headers);
  if (token) {
    headers.set("authorization", `Bearer ${token}`);
  }
  const response = await fetch(input, { ...init, headers });
  if (response.status === 401 && options?.authRedirect !== false) {
    clearToken();
    if (
      typeof window !== "undefined" &&
      !window.location.pathname.startsWith("/login")
    ) {
      window.location.replace("/login");
    }
  }
  return response;
}

/** 未登录时跳转登录页并返回 null，已登录返回 token。 */
export function requireLogin(): string | null {
  if (typeof window === "undefined") return null;
  const token = getToken();
  if (!token) {
    window.location.replace("/login");
    return null;
  }
  return token;
}
