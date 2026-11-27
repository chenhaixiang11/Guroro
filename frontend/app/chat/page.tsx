"use client";

import { useEffect } from "react";

export default function ChatRedirect() {
  useEffect(() => {
    const code = new URLSearchParams(window.location.search).get("character");
    window.location.replace(
      code ? `/?character=${encodeURIComponent(code)}` : "/",
    );
  }, []);

  return (
    <div className="flex h-dvh items-center justify-center text-sm text-muted">
      正在进入聊天…
    </div>
  );
}
