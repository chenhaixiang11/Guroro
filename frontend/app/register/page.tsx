"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

type RegisterResponse = { detail?: string };

export default function RegisterPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [nickname, setNickname] = useState("");
  const [isAdmin, setIsAdmin] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    const name = username.trim();
    const nick = nickname.trim();
    if (name.length < 3 || name.length > 20) {
      setError("用户名需为 3–20 个字符");
      return;
    }
    if (password.length < 6 || password.length > 32) {
      setError("密码需为 6–32 个字符");
      return;
    }
    if (nick.length > 20) {
      setError("昵称最多 20 个字符");
      return;
    }

    setSubmitting(true);
    setError("");

    try {
      const response = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          username: name,
          password,
          nickname: nick || undefined,
          is_admin: isAdmin,
        }),
      });
      const data = (await response
        .json()
        .catch(() => null)) as RegisterResponse | null;

      if (!response.ok) {
        setError(data?.detail ?? "注册失败，请稍后再试");
        return;
      }

      router.replace("/login?registered=1");
    } catch {
      setError("无法连接服务，请稍后再试");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-dvh items-center justify-center bg-page px-4 py-10">
      <div className="w-full max-w-sm rounded-3xl border border-line bg-card p-6">
        <div className="flex items-center gap-2.5">
          <Image
            src="/guroro.png"
            alt="Guroro"
            width={40}
            height={40}
            unoptimized
            className="h-10 w-10 shrink-0 rounded-2xl border border-line object-cover"
          />
          <div>
            <h1 className="text-lg font-semibold text-ink">注册 Guroro</h1>
            <p className="text-xs text-muted">创建账号，开始被记住的聊天</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 grid gap-3">
          <label className="grid gap-1 text-xs text-muted">
            用户名
            <input
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              maxLength={20}
              autoComplete="username"
              placeholder="3–20 个字符"
              className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none transition-colors placeholder:text-muted focus:border-brand"
            />
          </label>

          <label className="grid gap-1 text-xs text-muted">
            密码
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              maxLength={32}
              autoComplete="new-password"
              placeholder="6–32 个字符"
              className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none transition-colors placeholder:text-muted focus:border-brand"
            />
          </label>

          <label className="grid gap-1 text-xs text-muted">
            昵称（可选）
            <input
              value={nickname}
              onChange={(event) => setNickname(event.target.value)}
              maxLength={20}
              placeholder="最多 20 个字符"
              className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none transition-colors placeholder:text-muted focus:border-brand"
            />
          </label>

          <label className="flex items-start gap-2 rounded-2xl border border-line bg-page px-3 py-2 text-xs text-muted">
            <input
              type="checkbox"
              checked={isAdmin}
              onChange={(event) => setIsAdmin(event.target.checked)}
              className="mt-0.5"
            />
            <span>
              <span className="font-medium text-ink">注册为管理员账号</span>
              <br />
              管理员可编辑内置四角色并全局生效，内置角色仍不可删除
            </span>
          </label>

          {error && (
            <p className="rounded-2xl bg-red-50 px-3 py-2 text-xs text-red-500">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="mt-1 rounded-full bg-brand px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-brand-strong disabled:bg-line disabled:text-muted"
          >
            {submitting ? "注册中…" : "注册"}
          </button>
        </form>

        <p className="mt-4 text-center text-xs text-muted">
          已有账号？
          <Link
            href="/login"
            className="ml-1 font-medium text-brand-strong underline-offset-4 hover:underline"
          >
            去登录
          </Link>
        </p>
      </div>
    </div>
  );
}
