"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { authFetch, clearToken, getToken, setToken } from "@/lib/auth";

type Me = {
  id?: number;
  username?: string;
  nickname?: string | null;
  is_admin?: boolean;
  token?: string;
};

/** 顶栏用户入口：显示昵称与身份，点击打开资料弹窗（改昵称 / 改密码 / 退出）。 */
export function UserBadge() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);

  const [open, setOpen] = useState(false);
  const [nickname, setNickname] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }

    let active = true;

    async function loadMe() {
      try {
        const response = await authFetch("/api/auth/me", {
          cache: "no-store",
        });
        const data = (await response
          .json()
          .catch(() => null)) as Me | null;
        if (!active) return;
        if (response.ok && data) {
          setMe(data);
          setNickname(data.nickname?.trim() || data.username || "");
        }
      } catch {
        // 加载失败时按钮仍可退出登录
      }
    }

    void loadMe();

    return () => {
      active = false;
    };
  }, [router]);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 3000);
    return () => clearTimeout(timer);
  }, [notice]);

  function logout() {
    clearToken();
    router.replace("/login");
  }

  function openModal() {
    setNickname(me?.nickname?.trim() || me?.username || "");
    setCurrentPassword("");
    setNewPassword("");
    setError("");
    setNotice("");
    setOpen(true);
  }

  async function save() {
    if (saving) return;
    const name = nickname.trim();
    if (name.length > 20) {
      setError("昵称最多 20 个字符");
      return;
    }
    const wantsPassword = Boolean(currentPassword) || Boolean(newPassword);
    if (wantsPassword) {
      if (!currentPassword || !newPassword) {
        setError("修改密码需同时填写原密码与新密码");
        return;
      }
      if (newPassword.length < 6 || newPassword.length > 32) {
        setError("新密码需为 6–32 个字符");
        return;
      }
    }

    const nicknameChanged = name && name !== (me?.nickname ?? "");
    if (!nicknameChanged && !wantsPassword) {
      setError("没有需要保存的修改");
      return;
    }

    setSaving(true);
    setError("");
    try {
      const payload: Record<string, string> = {};
      if (nicknameChanged) payload.nickname = name;
      if (wantsPassword) {
        payload.current_password = currentPassword;
        payload.new_password = newPassword;
      }
      const response = await authFetch(
        "/api/auth/me",
        {
          method: "PATCH",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(payload),
        },
        { authRedirect: false },
      );
      const data = (await response.json().catch(() => null)) as
        | (Me & { detail?: string })
        | null;
      if (!response.ok) {
        setError(data?.detail ?? "保存失败，请稍后再试");
        return;
      }
      // 改密后后端会换发新 token，旧 token 已立即失效
      if (data?.token) setToken(data.token);
      setMe(data);
      setNickname(data?.nickname?.trim() || data?.username || "");
      setCurrentPassword("");
      setNewPassword("");
      setNotice("资料已更新");
    } catch {
      setError("无法连接服务，请稍后再试");
    } finally {
      setSaving(false);
    }
  }

  const displayName = me?.nickname?.trim() || me?.username || "";

  if (!me) return null;

  return (
    <>
      <button
        type="button"
        onClick={openModal}
        title="编辑我的资料"
        className="flex shrink-0 items-center gap-1.5 rounded-full border border-line bg-card px-2 py-1 transition-colors hover:bg-brand-soft sm:gap-2 sm:px-2.5"
      >
        <span className="max-w-16 truncate text-xs font-medium text-ink sm:max-w-28">
          {displayName || "我的资料"}
        </span>
        {me?.is_admin && (
          <span className="rounded-full bg-brand-soft px-1.5 py-0.5 text-[10px] font-medium text-brand-strong">
            管理员
          </span>
        )}
        <span aria-hidden className="text-[11px] text-muted">
          ▾
        </span>
      </button>

      {open && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/30 px-4"
          onClick={() => setOpen(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="我的资料"
            className="w-full max-w-sm rounded-3xl border border-line bg-card p-5 shadow-lg"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-ink">我的资料</h2>
              <button
                type="button"
                aria-label="关闭"
                onClick={() => setOpen(false)}
                className="flex h-7 w-7 items-center justify-center rounded-full text-lg leading-none text-muted transition-colors hover:bg-brand-soft hover:text-brand-strong"
              >
                ×
              </button>
            </div>

            <div className="mt-3 flex items-center gap-2 text-xs text-muted">
              <span>用户名：{me?.username ?? ""}</span>
              <span
                className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                  me?.is_admin
                    ? "bg-brand-soft text-brand-strong"
                    : "bg-page text-muted"
                }`}
              >
                {me?.is_admin ? "管理员" : "普通用户"}
              </span>
            </div>

            <div className="mt-4 grid gap-3">
              <label className="grid gap-1 text-xs text-muted">
                昵称
                <input
                  value={nickname}
                  maxLength={20}
                  onChange={(event) => setNickname(event.target.value)}
                  className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none transition-colors placeholder:text-muted focus:border-brand"
                />
              </label>

              <div className="rounded-2xl border border-line bg-page p-3">
                <p className="text-xs font-medium text-ink">修改密码</p>
                <p className="mt-0.5 text-[11px] text-muted">
                  不改密码可留空；修改需验证原密码
                </p>
                <input
                  type="password"
                  value={currentPassword}
                  autoComplete="current-password"
                  placeholder="原密码"
                  onChange={(event) => setCurrentPassword(event.target.value)}
                  className="mt-2 w-full rounded-xl border border-line bg-card px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                />
                <input
                  type="password"
                  value={newPassword}
                  autoComplete="new-password"
                  placeholder="新密码（6–32 位）"
                  onChange={(event) => setNewPassword(event.target.value)}
                  className="mt-2 w-full rounded-xl border border-line bg-card px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                />
              </div>

              {error && (
                <p className="rounded-2xl bg-red-50 px-3 py-2 text-xs text-red-500">
                  {error}
                </p>
              )}
              {notice && (
                <p className="rounded-2xl bg-brand-soft px-3 py-2 text-xs text-brand-strong">
                  {notice}
                </p>
              )}
            </div>

            <div className="mt-5 flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={logout}
                className="rounded-full px-3 py-1.5 text-xs text-muted transition-colors hover:bg-red-50 hover:text-red-500"
              >
                退出登录
              </button>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  className="rounded-full border border-line px-4 py-1.5 text-xs font-medium text-ink"
                >
                  取消
                </button>
                <button
                  type="button"
                  onClick={() => void save()}
                  disabled={saving}
                  className="rounded-full bg-brand px-4 py-1.5 text-xs font-medium text-white transition-colors hover:bg-brand-strong disabled:bg-line disabled:text-muted"
                >
                  {saving ? "保存中" : "保存"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
