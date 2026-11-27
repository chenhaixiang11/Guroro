"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

type Memory = {
  id: number;
  key: string;
  value: string;
  source: string;
  confidence: number;
  created_at: string;
  updated_at: string;
};

const KEY_LABELS: Record<string, string> = {
  nickname: "称呼",
  favorite_color: "喜欢的颜色",
  favorite_animal: "喜欢的动物",
  favorite_drink: "喜欢的饮品",
  favorite_food: "喜欢的食物",
  dislike_drink: "不喜欢的饮品",
  dislike_food: "不喜欢的食物",
  favorite_other: "喜欢的其他事物",
  dislike_other: "不喜欢的其他事物",
  birthday: "生日",
};

const SOURCE_LABELS: Record<string, string> = {
  explicit: "明确告知",
  implicit: "对话推测",
};

function formatTime(value: string) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export default function MemoriesPage() {
  const [memories, setMemories] = useState<Memory[]>([]);
  const [phase, setPhase] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [clearing, setClearing] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [notice, setNotice] = useState("");

  async function load() {
    setPhase("loading");
    setError("");

    try {
      const response = await fetch("/api/memories");
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data?.detail ?? "加载记忆失败");
      }
      setMemories(Array.isArray(data) ? data : []);
      setPhase("ready");
    } catch (loadError) {
      setError(
        loadError instanceof Error ? loadError.message : "加载记忆失败",
      );
      setPhase("error");
    }
  }

  useEffect(() => {
    void load();
  }, []);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 4000);
    return () => clearTimeout(timer);
  }, [notice]);

  async function removeOne(id: number) {
    if (deletingId !== null) return;

    setDeletingId(id);
    setError("");

    try {
      const response = await fetch(`/api/memories/${id}`, {
        method: "DELETE",
      });
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(data?.detail ?? "删除失败");
      }
      setMemories((prev) => prev.filter((item) => item.id !== id));
      setNotice("已删除这条记忆");
    } catch (deleteError) {
      setError(
        deleteError instanceof Error ? deleteError.message : "删除失败",
      );
    } finally {
      setDeletingId(null);
    }
  }

  async function clearAll() {
    if (clearing) return;

    setClearing(true);
    setError("");

    try {
      const response = await fetch("/api/memories", { method: "DELETE" });
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(data?.detail ?? "清空失败");
      }
      setMemories([]);
      setConfirmClear(false);
      setNotice("已清空全部记忆");
    } catch (clearError) {
      setError(clearError instanceof Error ? clearError.message : "清空失败");
    } finally {
      setClearing(false);
    }
  }

  return (
    <div className="min-h-dvh bg-page">
      <div className="mx-auto w-full max-w-3xl px-4 py-6 sm:py-10">
        <header className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link
              href="/"
              aria-label="返回聊天"
              className="flex h-9 w-9 items-center justify-center rounded-full border border-line bg-card text-muted transition-colors hover:text-brand-strong"
            >
              ←
            </Link>
            <div>
              <h1 className="text-2xl font-semibold text-ink">记忆</h1>
              <p className="text-xs text-muted">Guroro 记住的关于你的偏好</p>
            </div>
          </div>
          {memories.length > 0 && !confirmClear && (
            <button
              type="button"
              onClick={() => setConfirmClear(true)}
              className="rounded-full border border-red-200 bg-card px-4 py-2 text-xs font-medium text-red-500 transition-colors hover:bg-red-50"
            >
              清空全部
            </button>
          )}
        </header>

        {confirmClear && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-600">
            <span>确定清空全部记忆？此操作不可恢复。</span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setConfirmClear(false)}
                className="rounded-full border border-line bg-card px-3 py-1 text-ink"
              >
                取消
              </button>
              <button
                type="button"
                onClick={() => void clearAll()}
                disabled={clearing}
                className="rounded-full bg-red-500 px-3 py-1 text-white disabled:opacity-60"
              >
                {clearing ? "清空中" : "确认清空"}
              </button>
            </div>
          </div>
        )}

        {notice && (
          <div className="mt-4 rounded-xl border border-line bg-brand-soft px-3 py-2 text-xs text-brand-strong">
            {notice}
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600">
            {error}
          </div>
        )}

        {phase === "loading" && (
          <div className="mt-6 space-y-3">
            {[0, 1, 2].map((item) => (
              <div
                key={item}
                className="h-28 animate-pulse rounded-2xl border border-line bg-card"
              />
            ))}
          </div>
        )}

        {phase === "error" && (
          <div className="mt-6 rounded-3xl border border-line bg-card px-6 py-14 text-center">
            <p className="text-base font-medium text-ink">没能加载记忆</p>
            <p className="mt-2 text-sm text-muted">{error}</p>
            <button
              type="button"
              onClick={() => void load()}
              className="mt-5 rounded-full bg-brand px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-brand-strong"
            >
              重新加载
            </button>
          </div>
        )}

        {phase === "ready" && memories.length === 0 && (
          <div className="mt-6 rounded-3xl border border-dashed border-line bg-card px-6 py-16 text-center">
            <p className="text-base font-medium text-ink">还没有记忆</p>
            <p className="mt-1 text-sm text-muted">
              去聊天里告诉伙伴你喜欢什么，它会记住。
            </p>
            <Link
              href="/"
              className="mt-5 inline-block rounded-full bg-brand px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-brand-strong"
            >
              去聊天
            </Link>
          </div>
        )}

        {phase === "ready" && memories.length > 0 && (
          <div className="mt-6 space-y-3">
            {memories.map((memory) => (
              <article
                key={memory.id}
                className="rounded-2xl border border-line bg-card p-4"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-xs text-muted">
                      {KEY_LABELS[memory.key] ?? memory.key}
                    </p>
                    <p className="mt-1 break-words text-lg font-medium text-ink">
                      {memory.value}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => void removeOne(memory.id)}
                    disabled={deletingId === memory.id}
                    className="shrink-0 rounded-full border border-line px-3 py-1 text-xs text-muted transition-colors hover:border-red-200 hover:text-red-500 disabled:opacity-60"
                  >
                    {deletingId === memory.id ? "删除中" : "删除"}
                  </button>
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-muted">
                  <span className="rounded-full bg-brand-soft px-2 py-0.5 font-medium text-brand-strong">
                    {SOURCE_LABELS[memory.source] ?? memory.source}
                  </span>
                  <span>置信度 {Math.round((memory.confidence ?? 0) * 100)}%</span>
                  <span>更新于 {formatTime(memory.updated_at)}</span>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
