"use client";

import Image from "next/image";
import { useEffect, useState } from "react";

import { authFetch } from "@/lib/auth";

const BUILTIN_CODES = new Set(["guga", "doro", "phoebe", "bigfish"]);

export type AvatarCharacter = {
  code: string;
  name: string;
  avatar_url?: string | null;
};

/** 统一头像：自定义上传图 > 内置角色图 > 名字首字色块。 */
export function CharacterAvatar({
  character,
  size = 40,
  className = "",
}: {
  character: AvatarCharacter;
  size?: number;
  className?: string;
}) {
  const remote = character.avatar_url ?? "";
  const [resolved, setResolved] = useState("");

  // 头像接口需要登录态，<img> 无法带 Authorization，改用带 token 的 fetch 转 blob
  useEffect(() => {
    if (!remote) {
      setResolved("");
      return;
    }
    if (!remote.startsWith("/api/")) {
      setResolved(remote);
      return;
    }

    let active = true;
    let objectUrl = "";
    void authFetch(remote, { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) return;
        const blob = await response.blob();
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setResolved(objectUrl);
      })
      .catch(() => {
        // 加载失败时保留占位
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [remote]);

  const src =
    resolved ||
    (BUILTIN_CODES.has(character.code)
      ? `/characters/${character.code}.jpg`
      : null);

  if (!src) {
    return (
      <span
        aria-label={`${character.name} 头像`}
        style={{ width: size, height: size, fontSize: Math.max(12, size * 0.4) }}
        className={`flex shrink-0 items-center justify-center rounded-full border border-line bg-brand-soft font-semibold text-brand-strong ${className}`}
      >
        {character.name.slice(0, 1)}
      </span>
    );
  }

  return (
    <Image
      src={src}
      alt={`${character.name} 头像`}
      width={size}
      height={size}
      unoptimized
      className={`shrink-0 rounded-full border border-line bg-brand-soft object-cover ${className}`}
    />
  );
}
