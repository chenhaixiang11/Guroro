"use client";

import Image from "next/image";
import Link from "next/link";
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";

import { STYLE_LABELS, TOOL_LABELS } from "@/lib/labels";

type Character = {
  id: number;
  code: string;
  name: string;
  persona: string;
  catchphrase: string;
  reply_suffix: string;
  default_reply_suffix: string;
  suffix_enabled: boolean;
  default_style: string;
  tools: string[];
  greeting: string;
};

type ToolInfo = { code: string; name: string; description: string };
type StyleInfo = { code: string; name: string };

type Session = {
  id: number;
  active_tool: string;
  emotion_style: string;
};

type ChatMessage = {
  id: number;
  role: "user" | "assistant";
  content: string;
  tool_code: string | null;
  created_at: string;
};

type HistorySession = {
  id: number;
  character_id: number;
  character_name: string;
  title: string;
  active_tool: string;
  emotion_style: string;
  created_at: string;
  updated_at: string;
};

function formatTime(value: string) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

function formatHistoryTime(value: string) {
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

async function fetchMessages(sessionId: number): Promise<ChatMessage[]> {
  const response = await fetch(`/api/sessions/${sessionId}/messages`);
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data?.detail ?? "加载消息失败");
  }
  return Array.isArray(data) ? data : [];
}

export default function Home() {
  const [phase, setPhase] = useState<"loading" | "error" | "ready">("loading");
  const [bootError, setBootError] = useState("");
  const [bootKey, setBootKey] = useState(0);

  const [characters, setCharacters] = useState<Character[]>([]);
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [styles, setStyles] = useState<StyleInfo[]>([]);
  const [history, setHistory] = useState<HistorySession[]>([]);
  const [deletingSessionId, setDeletingSessionId] = useState<number | null>(
    null,
  );
  const [activeCode, setActiveCode] = useState("");

  const [session, setSession] = useState<Session | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatLoading, setChatLoading] = useState(false);
  const [chatError, setChatError] = useState("");
  const [chatKey, setChatKey] = useState(0);

  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");

  const [suffixOpen, setSuffixOpen] = useState(false);
  const [suffixDraft, setSuffixDraft] = useState("");
  const [suffixEnabled, setSuffixEnabled] = useState(true);
  const [suffixSaving, setSuffixSaving] = useState(false);

  const bootedRef = useRef(false);
  const sessionCacheRef = useRef<Record<string, Session>>({});
  const sessionPromiseRef = useRef<Record<string, Promise<Session>>>({});
  const activeCodeRef = useRef("");
  const messagesRef = useRef<HTMLDivElement | null>(null);

  activeCodeRef.current = activeCode;

  const character = characters.find((item) => item.code === activeCode) ?? null;
  const characterRef = useRef<Character | null>(null);
  characterRef.current = character;

  useEffect(() => {
    if (bootedRef.current) return;
    bootedRef.current = true;

    async function boot() {
      setPhase("loading");
      setBootError("");

      try {
        const [charactersResponse, toolsResponse] = await Promise.all([
          fetch("/api/characters"),
          fetch("/api/tools"),
        ]);
        const charactersData = await charactersResponse.json();
        const toolsData = await toolsResponse.json();

        if (!charactersResponse.ok) {
          throw new Error(charactersData?.detail ?? "加载角色失败");
        }
        if (!toolsResponse.ok) {
          throw new Error(toolsData?.detail ?? "加载工具失败");
        }

        const list: Character[] = Array.isArray(charactersData)
          ? charactersData
          : [];
        if (!list.length) {
          throw new Error("还没有可用的伙伴");
        }

        const param = new URLSearchParams(window.location.search).get(
          "character",
        );
        const initial = list.find((item) => item.code === param) ?? list[0];

        setCharacters(list);
        setTools(Array.isArray(toolsData?.tools) ? toolsData.tools : []);
        setStyles(Array.isArray(toolsData?.styles) ? toolsData.styles : []);
        setActiveCode(initial.code);
        setPhase("ready");
      } catch (error) {
        setBootError(
          error instanceof Error ? error.message : "加载聊天界面失败",
        );
        setPhase("error");
      }
    }

    void boot();
  }, [bootKey]);

  async function refreshHistory() {
    try {
      const response = await fetch("/api/sessions");
      const data = await response.json();
      if (response.ok && Array.isArray(data)) {
        setHistory(data);
      }
    } catch {
      // 历史列表加载失败不打断聊天
    }
  }

  useEffect(() => {
    void refreshHistory();
  }, []);

  async function getSession(target: Character): Promise<Session> {
    const cached = sessionCacheRef.current[target.code];
    if (cached) return cached;

    if (!sessionPromiseRef.current[target.code]) {
      sessionPromiseRef.current[target.code] = (async () => {
        const response = await fetch("/api/sessions", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ character_id: target.id }),
        });
        const data = await response.json();
        if (!response.ok) {
          throw new Error(data?.detail ?? "创建会话失败");
        }
        const created: Session = {
          id: data.id,
          active_tool: data.active_tool,
          emotion_style: data.emotion_style,
        };
        sessionCacheRef.current[target.code] = created;
        void refreshHistory();
        return created;
      })().finally(() => {
        delete sessionPromiseRef.current[target.code];
      });
    }

    return sessionPromiseRef.current[target.code];
  }

  useEffect(() => {
    const target = characterRef.current;
    if (!target) return;
    const current: Character = target;
    const code = current.code;

    async function loadChat() {
      setChatLoading(true);
      setChatError("");
      setActionError("");
      setNotice("");
      setInput("");

      try {
        const activeSession = await getSession(current);
        const loaded = await fetchMessages(activeSession.id);
        if (activeCodeRef.current !== code) return;

        setSession(activeSession);
        setMessages(loaded);
        setSuffixDraft(current.reply_suffix);
        setSuffixEnabled(current.suffix_enabled);
      } catch (error) {
        if (activeCodeRef.current !== code) return;
        setChatError(
          error instanceof Error ? error.message : "进入聊天失败",
        );
      } finally {
        if (activeCodeRef.current === code) {
          setChatLoading(false);
        }
      }
    }

    void loadChat();
  }, [activeCode, chatKey]);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 4000);
    return () => clearTimeout(timer);
  }, [notice]);

  useEffect(() => {
    const container = messagesRef.current;
    if (!container) return;
    container.scrollTo({ top: container.scrollHeight });
  }, [messages, chatLoading]);

  async function submitMessage() {
    const text = input.trim();
    if (!text || !session || sending) return;

    setSending(true);
    setActionError("");
    setNotice("");

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ session_id: session.id, message: text }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data?.detail ?? "发送失败，请稍后再试");
      }

      setInput("");
      setMessages(await fetchMessages(session.id));
      void refreshHistory();

      if (Array.isArray(data.memory_updated) && data.memory_updated.length) {
        setNotice(
          `已记住：${data.memory_updated
            .map((item: { value: string }) => item.value)
            .join("、")}`,
        );
      }

      messagesRef.current?.scrollTo({
        top: messagesRef.current.scrollHeight,
        behavior: "smooth",
      });
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "发送失败");
    } finally {
      setSending(false);
    }
  }

  async function switchSession(patch: {
    tool_code?: string;
    emotion_style?: string;
  }) {
    if (!session || switching) return;

    setSwitching(true);
    setActionError("");

    try {
      const response = await fetch(`/api/sessions/${session.id}`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(patch),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data?.detail ?? "切换失败");
      }
      const updated = {
        ...session,
        active_tool: data.active_tool,
        emotion_style: data.emotion_style,
      };
      setSession(updated);
      if (character) {
        sessionCacheRef.current[character.code] = updated;
      }
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "切换失败");
    } finally {
      setSwitching(false);
    }
  }

  function openHistory(item: HistorySession) {
    if (sending) return;

    const target = characters.find(
      (entry) => entry.id === item.character_id,
    );
    if (!target) return;

    sessionCacheRef.current[target.code] = {
      id: item.id,
      active_tool: item.active_tool,
      emotion_style: item.emotion_style,
    };

    if (activeCode === target.code) {
      setChatKey((key) => key + 1);
    } else {
      setActiveCode(target.code);
    }
  }

  async function removeHistory(item: HistorySession) {
    if (deletingSessionId !== null || sending) return;

    setDeletingSessionId(item.id);
    setActionError("");

    try {
      const response = await fetch(`/api/sessions/${item.id}`, {
        method: "DELETE",
      });
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(data?.detail ?? "删除会话失败");
      }

      const target = characters.find(
        (entry) => entry.id === item.character_id,
      );
      if (target) {
        const cached = sessionCacheRef.current[target.code];
        if (cached?.id === item.id) {
          delete sessionCacheRef.current[target.code];
        }
      }

      setHistory((prev) => prev.filter((entry) => entry.id !== item.id));

      if (session?.id === item.id) {
        setSession(null);
        setMessages([]);
        setChatKey((key) => key + 1);
      }

      setNotice("已删除会话");
    } catch (error) {
      setActionError(
        error instanceof Error ? error.message : "删除会话失败",
      );
    } finally {
      setDeletingSessionId(null);
    }
  }

  async function saveSuffix() {
    if (!character || suffixSaving) return;

    setSuffixSaving(true);
    setActionError("");

    try {
      const response = await fetch(`/api/characters/${character.id}`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          reply_suffix: suffixDraft.trim(),
          suffix_enabled: suffixEnabled,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data?.detail ?? "保存尾音失败");
      }

      setCharacters((prev) =>
        prev.map((item) =>
          item.code === character.code
            ? {
                ...item,
                reply_suffix: data.reply_suffix,
                suffix_enabled: data.suffix_enabled,
              }
            : item,
        ),
      );
      setSuffixDraft(data.reply_suffix);
      setSuffixEnabled(data.suffix_enabled);
      setSuffixOpen(false);
      setNotice("尾音已更新，下一条回复生效");
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "保存尾音失败");
    } finally {
      setSuffixSaving(false);
    }
  }

  function restoreDefaultSuffix() {
    if (!character) return;
    setSuffixDraft(character.default_reply_suffix);
    setSuffixEnabled(true);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitMessage();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  }

  if (phase === "loading") {
    return (
      <div className="flex h-dvh w-full">
        <div className="hidden w-60 shrink-0 border-r border-line bg-card p-4 md:block">
          <div className="h-9 w-32 animate-pulse rounded-full bg-line" />
          <div className="mt-6 space-y-3">
            {[0, 1, 2, 3].map((item) => (
              <div
                key={item}
                className="h-14 animate-pulse rounded-2xl bg-page"
              />
            ))}
          </div>
        </div>
        <div className="flex flex-1 flex-col gap-3 p-6">
          <div className="h-12 w-48 animate-pulse rounded-full bg-line" />
          <div className="flex-1 animate-pulse rounded-3xl bg-card" />
        </div>
      </div>
    );
  }

  if (phase === "error") {
    return (
      <div className="flex h-dvh items-center justify-center px-5">
        <div className="w-full max-w-sm rounded-3xl border border-line bg-card px-6 py-12 text-center">
          <p className="text-base font-medium text-ink">没能加载聊天界面</p>
          <p className="mt-2 text-sm text-muted">{bootError}</p>
          <button
            type="button"
            onClick={() => {
              bootedRef.current = false;
              setBootKey((key) => key + 1);
            }}
            className="mt-6 rounded-full bg-brand px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-brand-strong"
          >
            重新加载
          </button>
        </div>
      </div>
    );
  }

  const mountedTools = character
    ? tools.filter((tool) => character.tools.includes(tool.code))
    : [];
  const avatar = character ? `/characters/${character.code}.jpg` : "";
  const activeStyleName = session
    ? (styles.find((style) => style.code === session.emotion_style)?.name ??
      STYLE_LABELS[session.emotion_style] ??
      session.emotion_style)
    : "";
  const suffixDirty = character
    ? suffixDraft.trim() !== character.reply_suffix ||
      suffixEnabled !== character.suffix_enabled
    : false;
  const orderedMessages = [...messages].reverse();
  const controlsDisabled = !session || switching || sending;

  return (
    <div className="flex h-dvh w-full flex-col md:flex-row">
      <aside className="flex w-full shrink-0 flex-col border-line bg-card md:h-dvh md:w-60 md:border-r">
        <div className="flex items-center gap-2.5 px-4 py-4">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand text-base font-semibold text-white">
            G
          </span>
          <div>
            <p className="text-sm font-semibold text-ink">Guroro 伙伴</p>
            <p className="text-[11px] text-muted">会被记住的聊天</p>
          </div>
        </div>

        <div className="flex gap-2 overflow-x-auto px-3 pb-3 md:flex-col md:gap-1.5 md:overflow-visible md:px-2">
          {characters.map((item) => {
            const active = item.code === activeCode;
            return (
              <button
                key={item.code}
                type="button"
                disabled={sending}
                onClick={() => setActiveCode(item.code)}
                className={`flex shrink-0 items-center gap-2.5 rounded-2xl px-2.5 py-2 text-left transition-colors md:w-full ${
                  active
                    ? "bg-brand-soft"
                    : "hover:bg-page disabled:opacity-60"
                }`}
              >
                <Image
                  src={`/characters/${item.code}.jpg`}
                  alt={`${item.name} 头像`}
                  width={40}
                  height={40}
                  className="h-10 w-10 shrink-0 rounded-full border border-line bg-brand-soft object-cover"
                />
                <div className="hidden min-w-0 md:block">
                  <p
                    className={`text-sm font-medium ${
                      active ? "text-brand-strong" : "text-ink"
                    }`}
                  >
                    {item.name}
                  </p>
                  <p className="truncate text-xs text-muted">
                    {item.catchphrase}
                  </p>
                </div>
              </button>
            );
          })}
        </div>

        <div className="flex min-h-0 flex-col border-t border-line px-2 pt-2 md:flex-1 md:pt-3">
          <p className="px-2 pb-1 text-[11px] font-medium text-muted">
            最近聊天
          </p>
          <div className="flex gap-1.5 overflow-x-auto pb-2 md:min-h-0 md:flex-1 md:flex-col md:gap-0 md:space-y-1 md:overflow-y-auto">
            {history.length === 0 && (
              <p className="px-2 py-3 text-xs text-muted">还没有聊天记录</p>
            )}
            {history.slice(0, 20).map((item) => {
              const activeItem = session?.id === item.id;
              const toolLabel =
                TOOL_LABELS[item.active_tool] ?? item.active_tool;
              return (
                <div
                  key={item.id}
                  className={`relative shrink-0 rounded-xl transition-colors md:w-full ${
                    activeItem ? "bg-brand-soft" : "hover:bg-page"
                  }`}
                >
                  <button
                    type="button"
                    disabled={sending}
                    onClick={() => openHistory(item)}
                    className="w-full rounded-xl px-2.5 py-2 pr-8 text-left disabled:opacity-60"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`truncate text-xs font-medium ${
                          activeItem ? "text-brand-strong" : "text-ink"
                        }`}
                      >
                        {item.character_name}
                      </span>
                      <span className="shrink-0 text-[10px] text-muted">
                        {formatHistoryTime(item.updated_at)}
                      </span>
                    </div>
                    <p className="mt-0.5 truncate text-[11px] text-muted">
                      {toolLabel} ·{" "}
                      {STYLE_LABELS[item.emotion_style] ??
                        item.emotion_style}
                    </p>
                  </button>
                  <button
                    type="button"
                    aria-label={`删除与${item.character_name}的会话`}
                    title="删除会话"
                    disabled={deletingSessionId === item.id || sending}
                    onClick={() => void removeHistory(item)}
                    className="absolute right-1 top-1 flex h-5 w-5 items-center justify-center rounded-full text-xs text-muted transition-colors hover:bg-red-50 hover:text-red-500 disabled:opacity-40"
                  >
                    ×
                  </button>
                </div>
              );
            })}
          </div>
        </div>

        <div className="hidden border-t border-line p-3 md:block">
          <Link
            href="/memories"
            className="flex items-center justify-center rounded-full border border-line px-4 py-2 text-sm font-medium text-ink transition-colors hover:bg-brand-soft hover:text-brand-strong"
          >
            记忆
          </Link>
        </div>
      </aside>

      <main className="flex min-h-0 flex-1 flex-col px-3 pt-3 sm:px-6 sm:pt-4">
        {character && (
          <>
            <header className="flex items-center gap-3 pb-3">
              <Image
                src={avatar}
                alt={`${character.name} 头像`}
                width={44}
                height={44}
                className="h-11 w-11 shrink-0 rounded-full border border-line bg-brand-soft object-cover"
              />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="text-lg font-semibold text-ink">
                    {character.name}
                  </h1>
                  {activeStyleName && (
                    <span className="rounded-full bg-brand-soft px-2.5 py-0.5 text-xs font-medium text-brand-strong">
                      {activeStyleName}
                    </span>
                  )}
                </div>
                <p className="mt-0.5 truncate text-xs text-muted">
                  {character.catchphrase}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSuffixOpen(true)}
                className="shrink-0 rounded-full border border-line bg-card px-3 py-1.5 text-xs font-medium text-ink transition-colors hover:bg-brand-soft hover:text-brand-strong"
              >
                <span
                  className={`mr-1 inline-block h-1.5 w-1.5 rounded-full ${
                    suffixEnabled ? "bg-brand" : "bg-muted"
                  }`}
                />
                尾音
              </button>
            </header>

            <div className="rounded-2xl border border-line bg-card px-3 py-3">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="mr-1 text-xs text-muted">工具</span>
                {mountedTools.map((tool) => (
                  <button
                    key={tool.code}
                    type="button"
                    title={tool.description}
                    disabled={controlsDisabled}
                    onClick={() =>
                      void switchSession({ tool_code: tool.code })
                    }
                    className={
                      session?.active_tool === tool.code
                        ? "rounded-full bg-brand px-3 py-1 text-xs font-medium text-white"
                        : "rounded-full border border-line px-3 py-1 text-xs text-muted transition-colors hover:border-brand hover:text-brand disabled:opacity-60"
                    }
                  >
                    {TOOL_LABELS[tool.code] ?? tool.name}
                  </button>
                ))}
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <span className="mr-1 text-xs text-muted">风格</span>
                {styles.map((style) => (
                  <button
                    key={style.code}
                    type="button"
                    disabled={controlsDisabled}
                    onClick={() =>
                      void switchSession({ emotion_style: style.code })
                    }
                    className={
                      session?.emotion_style === style.code
                        ? "rounded-full bg-brand px-3 py-1 text-xs font-medium text-white"
                        : "rounded-full border border-line px-3 py-1 text-xs text-muted transition-colors hover:border-brand hover:text-brand disabled:opacity-60"
                    }
                  >
                    {style.name}
                  </button>
                ))}
              </div>
            </div>

            {(actionError || notice) && (
              <div
                className={
                  actionError
                    ? "mt-3 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600"
                    : "mt-3 rounded-xl border border-line bg-brand-soft px-3 py-2 text-xs text-brand-strong"
                }
              >
                {actionError || notice}
              </div>
            )}

            <div
              ref={messagesRef}
              className="mt-3 flex-1 space-y-3 overflow-y-auto pb-4"
            >
              {chatLoading && (
                <div className="space-y-3">
                  <div className="h-16 w-3/5 animate-pulse rounded-2xl bg-card" />
                  <div className="ml-auto h-12 w-1/2 animate-pulse rounded-2xl bg-line" />
                </div>
              )}

              {!chatLoading && chatError && (
                <div className="rounded-2xl border border-line bg-card px-4 py-10 text-center">
                  <p className="text-sm font-medium text-ink">进入聊天失败</p>
                  <p className="mt-1 text-xs text-muted">{chatError}</p>
                  <button
                    type="button"
                    onClick={() => setChatKey((key) => key + 1)}
                    className="mt-4 rounded-full bg-brand px-4 py-2 text-xs font-medium text-white"
                  >
                    重试
                  </button>
                </div>
              )}

              {!chatLoading && !chatError && messages.length === 0 && (
                <p className="pt-10 text-center text-sm text-muted">
                  还没有消息，先打个招呼吧。
                </p>
              )}

              {!chatLoading &&
                !chatError &&
                orderedMessages.map((message) => {
                  const isUser = message.role === "user";
                  return (
                    <div
                      key={message.id}
                      className={`flex items-start gap-2 ${
                        isUser ? "justify-end" : "justify-start"
                      }`}
                    >
                      {!isUser && (
                        <Image
                          src={avatar}
                          alt=""
                          width={32}
                          height={32}
                          className="mt-1 h-8 w-8 shrink-0 rounded-full border border-line bg-brand-soft object-cover"
                        />
                      )}
                      <div className="max-w-[78%]">
                        {!isUser && message.tool_code && (
                          <span className="mb-1 inline-block rounded-full bg-brand-soft px-2 py-0.5 text-[11px] font-medium text-brand-strong">
                            {TOOL_LABELS[message.tool_code] ??
                              message.tool_code}
                          </span>
                        )}
                        <div
                          className={
                            isUser
                              ? "whitespace-pre-wrap break-words rounded-2xl rounded-tr-md bg-brand px-3.5 py-2.5 text-sm leading-6 text-white"
                              : "whitespace-pre-wrap break-words rounded-2xl rounded-tl-md border border-line bg-card px-3.5 py-2.5 text-sm leading-6 text-ink"
                          }
                        >
                          {message.content}
                        </div>
                        <p
                          className={`mt-1 text-[11px] text-muted ${
                            isUser ? "text-right" : ""
                          }`}
                        >
                          {formatTime(message.created_at)}
                        </p>
                      </div>
                    </div>
                  );
                })}

              {sending && (
                <div className="flex items-start gap-2">
                  <Image
                    src={avatar}
                    alt=""
                    width={32}
                    height={32}
                    className="mt-1 h-8 w-8 shrink-0 rounded-full border border-line bg-brand-soft object-cover"
                  />
                  <div className="rounded-2xl rounded-tl-md border border-line bg-card px-4 py-3.5">
                    <span className="flex gap-1">
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-muted [animation-delay:-0.2s]" />
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-muted [animation-delay:-0.1s]" />
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-muted" />
                    </span>
                  </div>
                </div>
              )}
            </div>

            <form
              onSubmit={handleSubmit}
              className="border-t border-line bg-page py-3"
            >
              <div className="flex items-end gap-2 rounded-2xl border border-line bg-card p-2 transition-colors focus-within:border-brand">
                <textarea
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={handleKeyDown}
                  rows={2}
                  disabled={!session || chatLoading}
                  placeholder={`和${character.name}说点什么…`}
                  className="max-h-32 flex-1 resize-none bg-transparent px-2 py-1 text-sm leading-6 text-ink outline-none placeholder:text-muted disabled:cursor-not-allowed"
                />
                <button
                  type="submit"
                  disabled={sending || !input.trim() || !session || chatLoading}
                  className="rounded-xl bg-brand px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-brand-strong disabled:bg-line disabled:text-muted"
                >
                  {sending ? "发送中" : "发送"}
                </button>
              </div>
              <p className="mt-2 text-center text-xs text-muted">
                Enter 发送，Shift + Enter 换行
              </p>
            </form>
          </>
        )}
      </main>

      {suffixOpen && character && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/30 px-4"
          onClick={() => setSuffixOpen(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="尾音设置"
            className="w-full max-w-sm rounded-3xl border border-line bg-card p-5 shadow-lg"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-ink">尾音设置</h2>
              <button
                type="button"
                aria-label="关闭"
                onClick={() => setSuffixOpen(false)}
                className="flex h-7 w-7 items-center justify-center rounded-full text-lg leading-none text-muted transition-colors hover:bg-brand-soft hover:text-brand-strong"
              >
                ×
              </button>
            </div>
            <p className="mt-1 text-xs text-muted">
              会加在 {character.name} 每条回复的末尾。
            </p>

            <div className="mt-4 flex items-center justify-between rounded-2xl border border-line bg-page px-3 py-2">
              <span className="text-sm text-ink">启用尾音</span>
              <button
                type="button"
                role="switch"
                aria-checked={suffixEnabled}
                aria-label="尾音开关"
                onClick={() => setSuffixEnabled((value) => !value)}
                className={`relative h-5 w-9 shrink-0 rounded-full transition-colors ${
                  suffixEnabled ? "bg-brand" : "bg-line"
                }`}
              >
                <span
                  className={`absolute top-0.5 h-4 w-4 rounded-full bg-white transition-transform ${
                    suffixEnabled ? "left-4" : "left-0.5"
                  }`}
                />
              </button>
            </div>

            <label className="mt-3 block text-xs text-muted">
              尾音内容
              <input
                value={suffixDraft}
                onChange={(event) => setSuffixDraft(event.target.value)}
                maxLength={20}
                placeholder={`默认：${character.default_reply_suffix || "无"}`}
                className="mt-1 w-full rounded-xl border border-line bg-page px-3 py-2 text-sm text-ink outline-none transition-colors placeholder:text-muted focus:border-brand"
              />
            </label>
            <p className="mt-1 text-[11px] text-muted">
              最多 20 个字，留空则不加。
            </p>

            <div className="mt-5 flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={restoreDefaultSuffix}
                className="rounded-full px-3 py-1.5 text-xs text-muted transition-colors hover:bg-brand-soft hover:text-brand-strong"
              >
                恢复默认
              </button>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setSuffixDraft(character.reply_suffix);
                    setSuffixEnabled(character.suffix_enabled);
                    setSuffixOpen(false);
                  }}
                  className="rounded-full border border-line px-4 py-1.5 text-xs font-medium text-ink"
                >
                  取消
                </button>
                <button
                  type="button"
                  onClick={() => void saveSuffix()}
                  disabled={suffixSaving || !suffixDirty}
                  className="rounded-full bg-brand px-4 py-1.5 text-xs font-medium text-white transition-colors hover:bg-brand-strong disabled:bg-line disabled:text-muted"
                >
                  {suffixSaving ? "保存中" : "保存"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
