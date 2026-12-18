"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { CharacterAvatar } from "@/components/character-avatar";
import { UserBadge } from "@/components/user-badge";
import { authFetch, getToken } from "@/lib/auth";
import { STYLE_LABELS, TOOL_LABELS } from "@/lib/labels";

type Character = {
  id: number;
  code: string;
  name: string;
  persona: string;
  profile: string;
  catchphrase: string;
  reply_suffix: string;
  default_reply_suffix: string;
  suffix_enabled: boolean;
  default_style: string;
  tools: string[];
  greeting: string;
  avatar_url: string | null;
  is_builtin: boolean;
  session_count: number;
  memory_count: number;
};

type ToolInfo = { code: string; name: string; description: string };
type StyleInfo = { code: string; name: string };

type FormState = {
  name: string;
  persona: string;
  profile: string;
  catchphrase: string;
  greeting: string;
  default_style: string;
  tools: string[];
  reply_suffix: string;
  suffix_enabled: boolean;
};

const EMPTY_FORM: FormState = {
  name: "",
  persona: "",
  profile: "",
  catchphrase: "",
  greeting: "",
  default_style: "gentle",
  tools: ["companion"],
  reply_suffix: "",
  suffix_enabled: true,
};

const MAX_AVATAR_BYTES = 2 * 1024 * 1024;

export default function CharactersPage() {
  const router = useRouter();

  useEffect(() => {
    if (!getToken()) router.replace("/login");
  }, [router]);

  const [characters, setCharacters] = useState<Character[]>([]);
  const [isAdmin, setIsAdmin] = useState(false);
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [styles, setStyles] = useState<StyleInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Character | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [avatarPreview, setAvatarPreview] = useState("");
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [characterResponse, toolResponse, meResponse] = await Promise.all([
        authFetch("/api/characters", { cache: "no-store" }),
        authFetch("/api/tools", { cache: "no-store" }),
        authFetch("/api/auth/me", { cache: "no-store" }),
      ]);
      if (!characterResponse.ok || !toolResponse.ok) {
        throw new Error("加载角色失败");
      }
      setCharacters(await characterResponse.json());
      const data = await toolResponse.json();
      setTools(data.tools ?? []);
      setStyles(data.styles ?? []);
      if (meResponse.ok) {
        const me = await meResponse.json().catch(() => null);
        setIsAdmin(Boolean(me?.is_admin));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载角色失败");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 3000);
    return () => clearTimeout(timer);
  }, [notice]);

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setAvatarPreview("");
    setFormError("");
    setModalOpen(true);
  }

  function openEdit(character: Character) {
    setEditing(character);
    setForm({
      name: character.name,
      persona: character.persona,
      profile: character.profile ?? "",
      catchphrase: character.catchphrase,
      greeting: character.greeting,
      default_style: character.default_style,
      tools: [...character.tools],
      reply_suffix: character.reply_suffix,
      suffix_enabled: character.suffix_enabled,
    });
    setAvatarPreview("");
    setFormError("");
    setModalOpen(true);
  }

  function closeModal() {
    if (saving) return;
    setModalOpen(false);
  }

  function toggleTool(code: string) {
    setForm((prev) => ({
      ...prev,
      tools: prev.tools.includes(code)
        ? prev.tools.filter((item) => item !== code)
        : [...prev.tools, code],
    }));
  }

  function handleAvatarFile(file: File | undefined) {
    if (!file) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setFormError("头像仅支持 PNG / JPEG / WebP");
      return;
    }
    if (file.size > MAX_AVATAR_BYTES) {
      setFormError("头像不能超过 2MB");
      return;
    }
    setFormError("");
    const reader = new FileReader();
    reader.onload = () => setAvatarPreview(String(reader.result ?? ""));
    reader.readAsDataURL(file);
  }

  async function save() {
    if (!form.name.trim() || !form.persona.trim()) {
      setFormError("名字与人设不能为空");
      return;
    }
    if (form.tools.length === 0) {
      setFormError("至少挂载一个工具");
      return;
    }
    setSaving(true);
    setFormError("");
    try {
      const payload: Record<string, unknown> = {
        ...form,
        name: form.name.trim(),
        persona: form.persona.trim(),
      };
      if (avatarPreview) payload.avatar = avatarPreview;
      const response = await authFetch(
        editing ? `/api/characters/${editing.id}` : "/api/characters",
        {
          method: editing ? "PATCH" : "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(payload),
        },
      );
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(data?.detail ?? "保存角色失败");
      }
      setModalOpen(false);
      setNotice(editing ? "角色已更新" : "角色已创建");
      await load();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "保存角色失败");
    } finally {
      setSaving(false);
    }
  }

  async function remove(character: Character) {
    if (character.session_count || character.memory_count) return;
    if (!window.confirm(`确定删除角色「${character.name}」吗？`)) return;
    try {
      const response = await authFetch(`/api/characters/${character.id}`, {
        method: "DELETE",
      });
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(data?.detail ?? "删除角色失败");
      }
      setNotice("角色已删除");
      await load();
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "删除角色失败");
    }
  }

  const previewCharacter = {
    code: editing?.code ?? "",
    name: form.name || "新角色",
    avatar_url: avatarPreview || editing?.avatar_url || null,
  };

  return (
    <div className="min-h-dvh bg-page">
      <div className="mx-auto w-full max-w-5xl px-4 py-6 sm:px-6">
        <header className="flex flex-wrap items-center gap-3 pb-6">
          <Link
            href="/"
            className="rounded-full border border-line bg-card px-3 py-1.5 text-sm text-ink transition-colors hover:bg-brand-soft hover:text-brand-strong"
          >
            返回聊天
          </Link>
          <div className="min-w-0 flex-1">
            <h1 className="text-xl font-semibold text-ink">角色管理</h1>
            <p className="text-xs text-muted">
              新增、编辑或删除角色；有会话或记忆的角色需先清理
            </p>
          </div>
          <button
            type="button"
            onClick={openCreate}
            className="rounded-full bg-brand px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-brand-strong"
          >
            新建角色
          </button>
          <UserBadge />
        </header>

        {notice && (
          <p className="mb-4 rounded-2xl bg-brand-soft px-4 py-2 text-sm text-brand-strong">
            {notice}
          </p>
        )}

        {loading && (
          <div className="grid gap-4 sm:grid-cols-2">
            {[0, 1, 2, 3].map((item) => (
              <div
                key={item}
                className="h-44 animate-pulse rounded-3xl border border-line bg-card"
              />
            ))}
          </div>
        )}

        {!loading && error && (
          <div className="rounded-3xl border border-line bg-card p-8 text-center">
            <p className="text-sm text-muted">{error}</p>
            <button
              type="button"
              onClick={() => void load()}
              className="mt-4 rounded-full bg-brand px-4 py-2 text-sm text-white"
            >
              重试
            </button>
          </div>
        )}

        {!loading && !error && (
          <div className="grid gap-4 sm:grid-cols-2">
            {characters.map((character) => {
              const custom = !character.is_builtin;
              const editable = custom || isAdmin;
              const locked = character.session_count > 0 || character.memory_count > 0;
              return (
                <article
                  key={character.id}
                  className="flex flex-col gap-3 rounded-3xl border border-line bg-card p-5"
                >
                  <div className="flex items-start gap-3">
                    <CharacterAvatar character={character} size={64} />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-base font-semibold text-ink">
                          {character.name}
                        </h2>
                        <span className="rounded-full bg-brand-soft px-2 py-0.5 text-[11px] font-medium text-brand-strong">
                          {STYLE_LABELS[character.default_style] ??
                            character.default_style}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 text-xs leading-5 text-muted">
                        {character.persona}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {character.tools.map((code) => (
                      <span
                        key={code}
                        className="rounded-full border border-line px-2 py-0.5 text-[11px] text-muted"
                      >
                        {TOOL_LABELS[code] ?? code}
                      </span>
                    ))}
                  </div>

                  <p className="text-[11px] text-muted">
                    会话 {character.session_count} · 记忆 {character.memory_count}
                  </p>

                  <div className="mt-auto flex flex-wrap items-center gap-2">
                    <Link
                      href={`/?character=${encodeURIComponent(character.code)}`}
                      className="rounded-full bg-brand px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-brand-strong"
                    >
                      开始聊天
                    </Link>
                    {editable && (
                      <button
                        type="button"
                        onClick={() => openEdit(character)}
                        className="rounded-full border border-line px-3 py-1.5 text-xs text-ink transition-colors hover:bg-brand-soft hover:text-brand-strong"
                      >
                        编辑
                      </button>
                    )}
                    {custom && (
                      <button
                        type="button"
                        disabled={locked}
                        onClick={() => void remove(character)}
                        title={
                          locked
                            ? "请先删除该角色的会话与记忆"
                            : "删除角色"
                        }
                        className="ml-auto rounded-full border border-line px-3 py-1.5 text-xs text-muted transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-500 disabled:cursor-not-allowed disabled:opacity-40"
                      >
                        删除
                      </button>
                    )}
                    {!custom && isAdmin && (
                      <span className="ml-auto text-[11px] text-muted">
                        内置角色 · 管理员可编辑
                      </span>
                    )}
                    {!editable && (
                      <span className="ml-auto text-[11px] text-muted">
                        内置角色只读
                      </span>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/30 p-4">
          <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-3xl bg-card p-5 shadow-xl">
            <div className="flex items-center justify-between pb-3">
              <h2 className="text-lg font-semibold text-ink">
                {editing ? "编辑角色" : "新建角色"}
              </h2>
              <button
                type="button"
                onClick={closeModal}
                className="flex h-8 w-8 items-center justify-center rounded-full text-muted transition-colors hover:bg-page"
                aria-label="关闭"
              >
                ×
              </button>
            </div>

            <div className="flex items-center gap-4 pb-4">
              <CharacterAvatar character={previewCharacter} size={72} />
              <div>
                <button
                  type="button"
                  onClick={() => fileRef.current?.click()}
                  className="rounded-full border border-line px-3 py-1.5 text-xs text-ink transition-colors hover:bg-brand-soft hover:text-brand-strong"
                >
                  上传头像
                </button>
                <p className="mt-1 text-[11px] text-muted">
                  PNG / JPEG / WebP，不超过 2MB
                </p>
                <input
                  ref={fileRef}
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  className="hidden"
                  onChange={(event) => handleAvatarFile(event.target.files?.[0])}
                />
              </div>
            </div>

            <div className="grid gap-3">
              <label className="grid gap-1 text-xs text-muted">
                名字
                <input
                  value={form.name}
                  maxLength={12}
                  onChange={(event) =>
                    setForm({ ...form, name: event.target.value })
                  }
                  className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                />
              </label>

              <label className="grid gap-1 text-xs text-muted">
                人设
                <textarea
                  value={form.persona}
                  maxLength={120}
                  rows={3}
                  onChange={(event) =>
                    setForm({ ...form, persona: event.target.value })
                  }
                  className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                />
              </label>

              <label className="grid gap-1 text-xs text-muted">
                设定全文（经历、人格、三观、与用户关系等）
                <textarea
                  value={form.profile}
                  maxLength={2000}
                  rows={7}
                  onChange={(event) =>
                    setForm({ ...form, profile: event.target.value })
                  }
                  className="resize-y rounded-2xl border border-line bg-page px-3 py-2 text-sm leading-6 text-ink outline-none focus:border-brand"
                  placeholder="可写这个角色的一生经历与故事、人格与表达方式、世界观/人生观/价值观、和用户的关系、当前目标……留空则只用上面的简短人设"
                />
                <span className="text-[11px] text-muted">
                  最多 2000 字，生成回复时按“人设 → 设定全文 → 记忆规则 → 记忆资料”拼装
                </span>
              </label>

              <div className="grid gap-3 sm:grid-cols-2">
                <label className="grid gap-1 text-xs text-muted">
                  口头禅
                  <input
                    value={form.catchphrase}
                    maxLength={20}
                    onChange={(event) =>
                      setForm({ ...form, catchphrase: event.target.value })
                    }
                    className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                  />
                </label>
                <label className="grid gap-1 text-xs text-muted">
                  尾音
                  <input
                    value={form.reply_suffix}
                    maxLength={20}
                    onChange={(event) =>
                      setForm({ ...form, reply_suffix: event.target.value })
                    }
                    className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                  />
                </label>
              </div>

              <label className="grid gap-1 text-xs text-muted">
                开场白（云端不可用时兜底）
                <input
                  value={form.greeting}
                  maxLength={100}
                  onChange={(event) =>
                    setForm({ ...form, greeting: event.target.value })
                  }
                  className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                />
              </label>

              <label className="grid gap-1 text-xs text-muted">
                默认风格
                <select
                  value={form.default_style}
                  onChange={(event) =>
                    setForm({ ...form, default_style: event.target.value })
                  }
                  className="rounded-2xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none focus:border-brand"
                >
                  {styles.map((style) => (
                    <option key={style.code} value={style.code}>
                      {style.name}
                    </option>
                  ))}
                </select>
              </label>

              <div>
                <p className="pb-1 text-xs text-muted">挂载工具</p>
                <div className="flex flex-wrap gap-2">
                  {tools.map((tool) => {
                    const checked = form.tools.includes(tool.code);
                    return (
                      <button
                        key={tool.code}
                        type="button"
                        onClick={() => toggleTool(tool.code)}
                        className={`rounded-full border px-3 py-1.5 text-xs transition-colors ${
                          checked
                            ? "border-brand bg-brand-soft text-brand-strong"
                            : "border-line text-muted hover:bg-page"
                        }`}
                      >
                        {tool.name}
                      </button>
                    );
                  })}
                </div>
              </div>

              <label className="flex items-center gap-2 text-xs text-muted">
                <input
                  type="checkbox"
                  checked={form.suffix_enabled}
                  onChange={(event) =>
                    setForm({ ...form, suffix_enabled: event.target.checked })
                  }
                />
                启用尾音
              </label>

              {formError && (
                <p className="rounded-2xl bg-red-50 px-3 py-2 text-xs text-red-500">
                  {formError}
                </p>
              )}
            </div>

            <div className="flex justify-end gap-2 pt-4">
              <button
                type="button"
                onClick={closeModal}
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
