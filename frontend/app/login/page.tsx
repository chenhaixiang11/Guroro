"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";

import { getToken, setToken } from "@/lib/auth";

type LoginResponse = { token?: string; detail?: string };

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const registered = searchParams.get("registered") === "1";

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (getToken()) router.replace("/");
  }, [router]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    const name = username.trim();
    if (name.length < 3 || name.length > 20) {
      setError("用户名需为 3–20 个字符");
      return;
    }
    if (password.length < 6 || password.length > 32) {
      setError("密码需为 6–32 个字符");
      return;
    }

    setSubmitting(true);
    setError("");

    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ username: name, password }),
      });
      const data = (await response
        .json()
        .catch(() => null)) as LoginResponse | null;

      if (!response.ok) {
        setError(data?.detail ?? "登录失败，请稍后再试");
        return;
      }
      if (!data?.token) {
        setError("登录失败，请稍后再试");
        return;
      }

      setToken(data.token);
      router.replace("/");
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
            <h1 className="text-lg font-semibold text-ink">登录 Guroro</h1>
            <p className="text-xs text-muted">登录后继续和伙伴聊天</p>
          </div>
        </div>

        {registered && !error && (
          <p className="mt-4 rounded-2xl bg-brand-soft px-3 py-2 text-xs text-brand-strong">
            注册成功，请登录
          </p>
        )}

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
              autoComplete="current-password"
              placeholder="6–32 个字符"
              className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none transition-colors placeholder:text-muted focus:border-brand"
            />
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
            {submitting ? "登录中…" : "登录"}
          </button>
        </form>

        <p className="mt-4 text-center text-xs text-muted">
          还没有账号？
          <Link
            href="/register"
            className="ml-1 font-medium text-brand-strong underline-offset-4 hover:underline"
          >
            去注册
          </Link>
        </p>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="min-h-dvh bg-page" />}>
      <LoginForm />
    </Suspense>
  );
}
