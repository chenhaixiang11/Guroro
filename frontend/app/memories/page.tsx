"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { CharacterAvatar } from "@/components/character-avatar";
import { UserBadge } from "@/components/user-badge";
import { authFetch, getToken } from "@/lib/auth";

type Character = {
  id: number;
  code: string;
  name: string;
  avatar_url: string | null;
};

type Memory = {
  id: number;
  character_id: number;
  key: string;
  value: string;
  kind: "fact" | "rule";
  source: string;
  confidence: number;
  created_at: string;
  updated_at: string;
};

type MemorySettings = {
  character_id: number;
  enabled: boolean;
  interval: number;
  max_items: number;
  max_length: number;
  pending_count: number;
  next_trigger_in: number;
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

const KEY_OPTIONS = Object.keys(KEY_LABELS);

// 自由记忆的常用标题，点击即可填入，仍可自行修改
const FACT_PRESETS = ["我是谁", "最近发生的事", "对我的要求"];
// 行为规则的常用写法：始终注入且优先于普通记忆
const RULE_PRESETS = [
  "始终用英语回答",
  "专注学习辅导",
  "专注情感陪伴",
  "回答简洁一点",
];

const MAX_VALUE_LENGTH = 200;

const SOURCE_LABELS: Record<string, string> = {
  explicit: "明确告知",
  implicit: "对话推测",
};

function formatTime(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

type FormState = { key: string; value: string; kind: "fact" | "rule"; source: string };
const EMPTY_FORM: FormState = {
  key: "",
  value: "",
  kind: "fact",
  source: "explicit",
};

export default function MemoriesPage() {
  const router = useRouter();

  useEffect(() => {
    if (!getToken()) router.replace("/login");
  }, [router]);

  const [characters, setCharacters] = useState<Character[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [memories, setMemories] = useState<Memory[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Memory | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const [settings, setSettings] = useState<MemorySettings | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsError, setSettingsError] = useState("");
  const [settingsSaving, setSettingsSaving] = useState(false);

  const selected = characters.find((item) => item.id === selectedId) ?? null;
  const settingsHint = !settings
    ? "自动记忆：暂时无法读取设置"
    : !settings.enabled
      ? "自动记忆：已关闭，仍保留手动记忆和关键词提取"
      : `自动记忆：每 ${settings.interval} 条你的消息整理一次，每次最多 ${settings.max_items} 条、每条 ${settings.max_length} 字${
          settings.next_trigger_in > 0
            ? `；再发 ${settings.next_trigger_in} 条消息整理`
            : "；下一条消息后整理"
        }`;
  // 规则置顶，其余保持按更新时间倒序
  const orderedMemories = [...memories].sort(
    (a, b) => Number(b.kind === "rule") - Number(a.kind === "rule"),
  );

  const loadCharacters = useCallback(async () => {
    const response = await authFetch("/api/characters", { cache: "no-store" });
    if (!response.ok) throw new Error("加载角色失败");
    const data: Character[] = await response.json();
    setCharacters(data);
    setSelectedId((current) => current ?? data[0]?.id ?? null);
  }, []);

  const loadMemories = useCallback(async (characterId: number) => {
    const response = await authFetch(
      `/api/memories?character_id=${characterId}`,
      { cache: "no-store" },
    );
    if (!response.ok) throw new Error("加载记忆失败");
    setMemories(await response.json());
  }, []);

  const loadSettings = useCallback(async (characterId: number) => {
    const response = await authFetch(
      `/api/memories/settings?character_id=${characterId}`,
      { cache: "no-store" },
    );
    if (!response.ok) throw new Error("加载推测设置失败");
    setSettings(await response.json());
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      await loadCharacters();
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }, [loadCharacters]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (selectedId === null) return;
    setLoading(true);
    setError("");
    setSettings(null);
    loadMemories(selectedId)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "加载记忆失败"),
      )
      .finally(() => setLoading(false));
    loadSettings(selectedId).catch(() => setSettings(null));
  }, [selectedId, loadMemories, loadSettings]);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 3000);
    return () => clearTimeout(timer);
  }, [notice]);

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormError("");
    setSettingsError("");
    if (selected) {
      loadSettings(selected.id).catch(() => setSettings(null));
    }
    setModalOpen(true);
  }

  function openEdit(memory: Memory) {
    setEditing(memory);
    setForm({
      key: memory.key,
      value: memory.value,
      kind: memory.kind === "rule" ? "rule" : "fact",
      source: memory.source,
    });
    setFormError("");
    setModalOpen(true);
  }

  async function save() {
    if (!selected) return;
    if (!form.key.trim() || !form.value.trim()) {
      setFormError("记忆点与内容不能为空");
      return;
    }
    setSaving(true);
    setFormError("");
    try {
      const response = await authFetch(
        editing ? `/api/memories/${editing.id}` : "/api/memories",
        {
          method: editing ? "PATCH" : "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(
            editing
              ? {
                  key: form.key.trim(),
                  value: form.value.trim(),
                  kind: form.kind,
                  source: form.source,
                }
              : {
                  character_id: selected.id,
                  key: form.key.trim(),
                  value: form.value.trim(),
                  kind: form.kind,
                  source: form.source,
                },
          ),
        },
      );
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(data?.detail ?? "保存记忆失败");
      }
      setModalOpen(false);
      setNotice(editing ? "记忆已更新" : "记忆已添加");
      await loadMemories(selected.id);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "保存记忆失败");
    } finally {
      setSaving(false);
    }
  }

  async function saveSettings() {
    if (!selected || !settings) return;
    setSettingsSaving(true);
    setSettingsError("");
    try {
      const response = await authFetch(
        `/api/memories/settings?character_id=${selected.id}`,
        {
          method: "PATCH",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({
            enabled: settings.enabled,
            interval: settings.interval,
            max_items: settings.max_items,
            max_length: settings.max_length,
          }),
        },
      );
      const data = await response.json().catch(() => null);
      if (!response.ok) {
        throw new Error(data?.detail ?? "保存推测设置失败");
      }
      setSettings(data);
      setNotice("AI 推测设置已更新");
    } catch (err) {
      setSettingsError(
        err instanceof Error ? err.message : "保存推测设置失败",
      );
    } finally {
      setSettingsSaving(false);
    }
  }

  async function remove(memory: Memory) {
    if (!window.confirm("确定删除这条记忆吗？")) return;
    try {
      const response = await authFetch(`/api/memories/${memory.id}`, {
        method: "DELETE",
      });
      if (!response.ok) throw new Error("删除失败");
      setNotice("记忆已删除");
      if (selected) await loadMemories(selected.id);
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "删除失败");
    }
  }

  async function clearAll() {
    if (!selected || memories.length === 0) return;
    if (
      !window.confirm(
        `确定清空「${selected.name}」的全部 ${memories.length} 条记忆吗？`,
      )
    ) {
      return;
    }
    try {
      const response = await authFetch(
        `/api/memories?character_id=${selected.id}`,
        { method: "DELETE" },
      );
      if (!response.ok) throw new Error("清空失败");
      setNotice("已清空该角色的记忆");
      await loadMemories(selected.id);
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "清空失败");
    }
  }

  return (
    <div className="min-h-dvh bg-page">
      <div className="mx-auto w-full max-w-3xl px-4 py-6 sm:px-6">
        <header className="flex flex-wrap items-center gap-3 pb-5">
          <Link
            href="/"
            className="rounded-full border border-line bg-card px-3 py-1.5 text-sm text-ink transition-colors hover:bg-brand-soft hover:text-brand-strong"
          >
            返回聊天
          </Link>
          <div className="min-w-0 flex-1">
            <h1 className="text-xl font-semibold text-ink">永久记忆</h1>
            <p className="text-xs text-muted">
              资料/偏好按最近 5 条注入；行为规则始终生效并优先
            </p>
            <p className="text-xs text-brand-strong">{settingsHint}</p>
          </div>
          <button
            type="button"
            onClick={openCreate}
            disabled={!selected}
            className="rounded-full bg-brand px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-brand-strong disabled:opacity-50"
          >
            新增记忆
          </button>
          <UserBadge />
        </header>

        {notice && (
          <p className="mb-4 rounded-2xl bg-brand-soft px-4 py-2 text-sm text-brand-strong">
            {notice}
          </p>
        )}

        <div className="mb-4 flex gap-2 overflow-x-auto pb-1">
          {characters.map((character) => {
            const active = character.id === selectedId;
            return (
              <button
                key={character.id}
                type="button"
                onClick={() => setSelectedId(character.id)}
                className={`flex shrink-0 items-center gap-2 rounded-full border px-3 py-1.5 text-sm transition-colors ${
                  active
                    ? "border-brand bg-brand-soft text-brand-strong"
                    : "border-line bg-card text-muted hover:bg-brand-soft"
                }`}
              >
                <CharacterAvatar character={character} size={24} />
                {character.name}
              </button>
            );
          })}
        </div>

        {loading && (
          <div className="space-y-3">
            {[0, 1, 2].map((item) => (
              <div
                key={item}
                className="h-24 animate-pulse rounded-3xl border border-line bg-card"
              />
            ))}
          </div>
        )}

        {!loading && error && (
          <div className="rounded-3xl border border-line bg-card p-8 text-center">
            <p className="text-sm text-muted">{error}</p>
            <button
              type="button"
              onClick={() => {
                if (selectedId !== null) void loadMemories(selectedId);
                else void load();
              }}
              className="mt-4 rounded-full bg-brand px-4 py-2 text-sm text-white"
            >
              重试
            </button>
          </div>
        )}

        {!loading && !error && memories.length === 0 && (
          <div className="rounded-3xl border border-line bg-card p-10 text-center">
            <p className="text-sm text-muted">
              {selected
                ? `「${selected.name}」还没有记忆`
                : "还没有角色"}
            </p>
            <p className="mt-1 text-xs text-muted">
              在聊天中说出偏好会自动记住；也可以点右上角手动添加“我是谁”“最近发生的事”等资料，或“始终用英语回答”等长期规则
            </p>
          </div>
        )}

        {!loading && !error && memories.length > 0 && (
          <>
            <div className="space-y-3">
              {orderedMemories.map((memory) => (
                <article
                  key={memory.id}
                  className="rounded-3xl border border-line bg-card p-4"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    {memory.kind === "rule" && (
                      <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-700">
                        规则
                      </span>
                    )}
                    <span className="rounded-full bg-brand-soft px-2.5 py-0.5 text-xs font-medium text-brand-strong">
                      {KEY_LABELS[memory.key] ?? memory.key}
                    </span>
                    <span className="text-[11px] text-muted">
                      {SOURCE_LABELS[memory.source] ?? memory.source} ·{" "}
                      {Math.round(memory.confidence * 100)}% ·{" "}
                      {formatTime(memory.updated_at)}
                    </span>
                    <div className="ml-auto flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => openEdit(memory)}
                        className="rounded-full border border-line px-2.5 py-1 text-[11px] text-ink transition-colors hover:bg-brand-soft hover:text-brand-strong"
                      >
                        编辑
                      </button>
                      <button
                        type="button"
                        onClick={() => void remove(memory)}
                        className="rounded-full border border-line px-2.5 py-1 text-[11px] text-muted transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-500"
                      >
                        删除
                      </button>
                    </div>
                  </div>
                  <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-ink">
                    {memory.value}
                  </p>
                </article>
              ))}
            </div>
            <div className="pt-4 text-right">
              <button
                type="button"
                onClick={() => void clearAll()}
                className="rounded-full border border-line px-3 py-1.5 text-xs text-muted transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-500"
              >
                清空「{selected?.name}」的记忆
              </button>
            </div>
          </>
        )}
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/30 p-4">
          <div className="max-h-[88vh] w-full max-w-md overflow-y-auto rounded-3xl bg-card p-5 shadow-xl">
            <div className="flex items-center justify-between pb-3">
              <h2 className="text-lg font-semibold text-ink">
                {editing ? "编辑记忆" : "新增记忆"}
              </h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="flex h-8 w-8 items-center justify-center rounded-full text-muted transition-colors hover:bg-page"
                aria-label="关闭"
              >
                ×
              </button>
            </div>

            <div className="grid gap-3">
              <div className="grid gap-1 text-xs text-muted">
                <span>类型</span>
                <div className="flex gap-2">
                  {[
                    { code: "fact" as const, label: "资料 / 偏好" },
                    { code: "rule" as const, label: "行为规则" },
                  ].map((item) => (
                    <button
                      key={item.code}
                      type="button"
                      onClick={() => setForm({ ...form, kind: item.code })}
                      className={`rounded-full border px-3 py-1.5 text-xs transition-colors ${
                        form.kind === item.code
                          ? "border-brand bg-brand-soft text-brand-strong"
                          : "border-line text-muted hover:bg-page"
                      }`}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
                <span className="text-[11px] text-muted">
                  {form.kind === "rule"
                    ? "行为规则始终注入并优先于普通记忆，不参与最近 5 条淘汰"
                    : "资料/偏好按更新时间取最近 5 条注入"}
                </span>
              </div>

              <label className="grid gap-1 text-xs text-muted">
                记忆点（标题）
                <input
                  list="memory-key-options"
                  value={form.key}
                  maxLength={40}
                  onChange={(event) =>
                    setForm({ ...form, key: event.target.value })
                  }
                  className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                  placeholder={
                    form.kind === "rule"
                      ? "如 始终用英语回答、专注情感陪伴"
                      : "如 我是谁、最近发生的事、对我的要求"
                  }
                />
                <datalist id="memory-key-options">
                  {KEY_OPTIONS.map((key) => (
                    <option key={key} value={key}>
                      {KEY_LABELS[key]}
                    </option>
                  ))}
                </datalist>
              </label>

              {!editing && (
                <div className="flex flex-wrap gap-2">
                  {(form.kind === "rule" ? RULE_PRESETS : FACT_PRESETS).map(
                    (key) => (
                      <button
                        key={key}
                        type="button"
                        onClick={() =>
                          setForm((prev) => ({
                            ...prev,
                            key,
                            value:
                              prev.kind === "rule" && !prev.value.trim()
                                ? key
                                : prev.value,
                          }))
                        }
                        className={`rounded-full border px-2.5 py-1 text-[11px] transition-colors ${
                          form.key === key
                            ? "border-brand bg-brand-soft text-brand-strong"
                            : "border-line text-muted hover:bg-page"
                        }`}
                      >
                        {key}
                      </button>
                    ),
                  )}
                </div>
              )}

              <label className="grid gap-1 text-xs text-muted">
                内容
                <textarea
                  value={form.value}
                  maxLength={MAX_VALUE_LENGTH}
                  rows={4}
                  onChange={(event) =>
                    setForm({ ...form, value: event.target.value })
                  }
                  className="resize-y rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                  placeholder={
                    form.kind === "rule"
                      ? "如：始终用英语回答我，遇到不会的词也用英语解释"
                      : "如：我是计算机专业的学生，最近在准备期末考试，希望你回答时简洁一点"
                  }
                />
                <span className="text-[11px] text-muted">
                  {form.kind === "rule"
                    ? `规则会作为“必须遵守”的要求注入聊天，最多 ${MAX_VALUE_LENGTH} 字`
                    : `资料会在聊天时作为背景信息提供给当前角色，最多 ${MAX_VALUE_LENGTH} 字`}
                </span>
              </label>

              <label className="grid gap-1 text-xs text-muted">
                来源
                <select
                  value={form.source}
                  onChange={(event) =>
                    setForm({ ...form, source: event.target.value })
                  }
                  className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                >
                  <option value="explicit">明确告知</option>
                  <option value="implicit">对话推测</option>
                </select>
              </label>

              {!editing && (
                <div className="rounded-2xl border border-line bg-page/60 p-3">
                  <button
                    type="button"
                    onClick={() => setSettingsOpen((value) => !value)}
                    className="flex w-full items-center justify-between text-xs font-medium text-ink"
                  >
                    <span>AI 自动记忆设置（当前角色）</span>
                    <span className="text-muted">
                      {settingsOpen ? "收起" : "展开"}
                    </span>
                  </button>
                  <p className="mt-1 text-[11px] text-muted">{settingsHint}</p>

                  {settingsOpen && settings && (
                    <div className="mt-3 grid gap-2">
                      <p className="rounded-xl bg-card px-3 py-2 text-[11px] leading-relaxed text-muted">
                        AI 会从聊天中挑出值得长期记住的信息（如身份、长期目标、稳定偏好），自动保存到下面的记忆列表；一次性情绪和闲聊不会记录。
                      </p>
                      <label className="flex items-center justify-between rounded-xl bg-card px-3 py-2 text-xs text-muted">
                        <span>开启自动记忆</span>
                        <input
                          type="checkbox"
                          checked={settings.enabled}
                          onChange={(event) =>
                            setSettings({
                              ...settings,
                              enabled: event.target.checked,
                            })
                          }
                          className="h-4 w-4"
                        />
                      </label>
                      <label className="flex items-center justify-between gap-2 rounded-xl bg-card px-3 py-2 text-xs text-muted">
                        <span>每</span>
                        <input
                          type="number"
                          min={1}
                          max={20}
                          value={settings.interval}
                          onChange={(event) =>
                            setSettings({
                              ...settings,
                              interval: Number(event.target.value),
                            })
                          }
                          className="w-14 rounded-lg border border-line bg-page px-2 py-1 text-center text-sm text-ink outline-none focus:border-brand"
                        />
                        <span className="flex-1">条你的消息，自动整理一次</span>
                      </label>
                      <label className="flex items-center justify-between gap-2 rounded-xl bg-card px-3 py-2 text-xs text-muted">
                        <span>每次最多整理</span>
                        <input
                          type="number"
                          min={1}
                          max={5}
                          value={settings.max_items}
                          onChange={(event) =>
                            setSettings({
                              ...settings,
                              max_items: Number(event.target.value),
                            })
                          }
                          className="w-14 rounded-lg border border-line bg-page px-2 py-1 text-center text-sm text-ink outline-none focus:border-brand"
                        />
                        <span className="flex-1">条</span>
                      </label>
                      <label className="flex items-center justify-between gap-2 rounded-xl bg-card px-3 py-2 text-xs text-muted">
                        <span>每条最多</span>
                        <input
                          type="number"
                          min={20}
                          max={200}
                          value={settings.max_length}
                          onChange={(event) =>
                            setSettings({
                              ...settings,
                              max_length: Number(event.target.value),
                            })
                          }
                          className="w-16 rounded-lg border border-line bg-page px-2 py-1 text-center text-sm text-ink outline-none focus:border-brand"
                        />
                        <span className="flex-1">字</span>
                      </label>
                      <button
                        type="button"
                        onClick={() => void saveSettings()}
                        disabled={settingsSaving}
                        className="mt-1 rounded-full border border-brand px-3 py-1.5 text-xs text-brand-strong disabled:opacity-50"
                      >
                        {settingsSaving ? "保存中…" : "保存设置"}
                      </button>
                    </div>
                  )}

                  {settingsOpen && !settings && (
                    <p className="mt-2 text-[11px] text-muted">
                      设置加载中…
                    </p>
                  )}
                  {settingsError && (
                    <p className="mt-2 rounded-xl bg-red-50 px-3 py-2 text-[11px] text-red-500">
                      {settingsError}
                    </p>
                  )}
                </div>
              )}

              {formError && (
                <p className="rounded-2xl bg-red-50 px-3 py-2 text-xs text-red-500">
                  {formError}
                </p>
              )}
            </div>

            <div className="flex justify-end gap-2 pt-4">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                disabled={saving}
                className="rounded-full border border-line px-4 py-2 text-sm text-ink disabled:opacity-50"
              >
                取消
              </button>
              <button
                type="button"
                onClick={() => void save()}
                disabled={saving}
                className="rounded-full bg-brand px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                {saving ? "保存中…" : "保存"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
