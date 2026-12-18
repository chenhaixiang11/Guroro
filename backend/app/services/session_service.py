"""会话服务：创建会话、校验角色与工具挂载、动态生成开场白。"""

import json
from datetime import datetime

from app.core.providers import CloudAPIProvider, ProviderError
from app.core.styles import STYLE_CONFIG
from app.models.database import connection
from app.services.character_voice import dedupe_repetition, with_reply_suffix
from app.services.memory_service import (
    describe_memories,
    describe_rules,
    recent_memories,
    rule_memories,
    wants_english,
)
from app.services.tool_registry import TOOL_REGISTRY


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _available(codes) -> str:
    return "、".join(codes)


def _time_hint() -> str:
    hour = datetime.now().hour
    if hour < 6:
        return "现在是凌晨"
    if hour < 11:
        return "现在是上午"
    if hour < 14:
        return "现在是中午"
    if hour < 18:
        return "现在是下午"
    return "现在是晚上"


def _generate_greeting(
    character: dict, emotion_style: str, memories: list[dict], rules: list[dict]
) -> str:
    """按人设与当前风格现写开场白；云端失败时回退人设卡默认开场白。"""
    style_name = STYLE_CONFIG[emotion_style]["name"]
    memory_hint = describe_memories(memories, limit=2)
    profile = str(character["profile"] or "").strip()
    system_prompt = f"你是{character['name']}。人设：{character['persona']}。"
    if profile:
        system_prompt += f"角色设定：{profile}。"
    system_prompt += (
        "现在用户刚打开和你的聊天窗口，请写一句自然、口语化的开场白。"
        "硬性要求：不要自我介绍；不要出现“今天过得怎么样”“最近怎么样”“想聊点什么”"
        "这类套话；称呼对方为“你”，不用“您”。"
        "先说你此刻正在做的一件小事（自己随机想象，要具体、每次不同），"
        f"再顺势关心一下对方；语气符合「{style_name}」风格，"
        "只输出开场白本身，不超过两句、50 字以内。"
    )
    rule_clause = describe_rules(rules)
    if rule_clause:
        system_prompt += f"以下是用户设定的长期规则：{rule_clause}。"
    user_prompt = (
        f"{_time_hint()}。请随机想象你此刻正在做的一件小事，"
        "开场白要具体、不要模板化。"
    )
    if memory_hint:
        user_prompt += (
            f"如果合适，可以自然带到用户的偏好：{memory_hint}；"
            "不要复述成清单或硬凑。"
        )
    try:
        greeting = CloudAPIProvider(
            timeout=20.0, temperature=0.95, max_tokens=120
        ).generate(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        ).strip()
    except ProviderError:
        greeting = ""

    if not greeting:
        greeting = character["greeting"]

    greeting = dedupe_repetition(greeting.replace("您", "你"))
    return with_reply_suffix(
        greeting,
        character["reply_suffix"],
        bool(character["suffix_enabled"]) and not wants_english(rules),
    )


def create_session(
    user_id: int,
    character_id: int,
    tool_code: str | None,
    emotion_style: str | None,
) -> dict:
    """校验通过后建会话并写入开场白；错误用 LookupError(404) / ValueError(422) 表达。"""
    with connection() as conn:
        character = conn.execute(
            "SELECT id, code, name, persona, profile, catchphrase, reply_suffix, suffix_enabled, "
            "default_style, tools, greeting FROM characters "
            "WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
            (character_id, user_id),
        ).fetchone()
    if character is None:
        raise LookupError(f"角色 {character_id} 不存在")

    mounted = json.loads(character["tools"])

    if tool_code is None:
        tool_code = mounted[0] if mounted else "companion"
    elif tool_code not in TOOL_REGISTRY:
        raise ValueError(f"工具 {tool_code} 未注册，可用取值：{_available(TOOL_REGISTRY)}")
    elif tool_code not in mounted:
        raise ValueError(
            f"角色 {character['name']} 未挂载工具 {tool_code}，可用取值：{_available(mounted)}"
        )

    if emotion_style is None:
        emotion_style = character["default_style"]
    elif emotion_style not in STYLE_CONFIG:
        raise ValueError(
            f"情感风格 {emotion_style} 不存在，可用取值：{_available(STYLE_CONFIG)}"
        )

    greeting = _generate_greeting(
        character,
        emotion_style,
        recent_memories(user_id, character_id, 5),
        rule_memories(user_id, character_id),
    )

    now = _now()
    with connection() as conn:
        cursor = conn.execute(
            "INSERT INTO sessions (user_id, character_id, active_tool, emotion_style, title, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, character_id, tool_code, emotion_style, f"和 {character['name']} 的聊天", now, now),
        )
        session_id = cursor.lastrowid
        conn.execute(
            "INSERT INTO messages (session_id, role, content, tool_code, created_at) "
            "VALUES (?, 'assistant', ?, NULL, ?)",
            (session_id, greeting, now),
        )

    return {
        "id": session_id,
        "character_id": character_id,
        "active_tool": tool_code,
        "emotion_style": emotion_style,
        "greeting": greeting,
        "created_at": now,
    }


def list_sessions(user_id: int) -> list[dict]:
    """当前用户真正聊过的会话，按 updated_at 倒序；只有开场白的草稿不展示。"""
    with connection() as conn:
        rows = conn.execute(
            "SELECT s.id, s.character_id, c.name AS character_name, s.title, "
            "s.active_tool, s.emotion_style, s.created_at, s.updated_at "
            "FROM sessions s JOIN characters c ON c.id = s.character_id "
            "WHERE s.user_id = ? AND EXISTS ("
            "  SELECT 1 FROM messages m WHERE m.session_id = s.id AND m.role = 'user'"
            ") "
            "ORDER BY s.updated_at DESC, s.id DESC",
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def list_messages(user_id: int, session_id: int) -> list[dict]:
    """会话全部消息，按 created_at 倒序（最新在前）；非本人会话按不存在处理。"""
    with connection() as conn:
        exists = conn.execute(
            "SELECT 1 FROM sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id),
        ).fetchone()
        if exists is None:
            raise LookupError(f"会话 {session_id} 不存在")
        rows = conn.execute(
            "SELECT id, session_id, role, content, tool_code, created_at "
            "FROM messages WHERE session_id = ? ORDER BY created_at DESC, id DESC",
            (session_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def delete_session(user_id: int, session_id: int) -> None:
    """删除本人会话，级联删除消息与工具调用记录。"""
    with connection() as conn:
        cursor = conn.execute(
            "DELETE FROM sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id),
        )
        if cursor.rowcount == 0:
            raise LookupError(f"会话 {session_id} 不存在")


def update_session(
    user_id: int,
    session_id: int,
    tool_code: str | None,
    emotion_style: str | None,
    title: str | None = None,
) -> dict:
    """切换当前工具、风格或修改标题，返回更新后的会话；非本人会话按不存在处理。"""
    if tool_code is None and emotion_style is None and title is None:
        raise ValueError("tool_code、emotion_style 与 title 至少传一个")

    with connection() as conn:
        session = conn.execute(
            "SELECT s.id, s.character_id, c.name AS character_name, s.title, "
            "s.active_tool, s.emotion_style, s.created_at, s.updated_at, c.tools "
            "FROM sessions s JOIN characters c ON c.id = s.character_id "
            "WHERE s.id = ? AND s.user_id = ?",
            (session_id, user_id),
        ).fetchone()
    if session is None:
        raise LookupError(f"会话 {session_id} 不存在")

    new_title = session["title"]
    if title is not None:
        new_title = title.strip()
        if not new_title:
            raise ValueError("会话名称不能为空")

    mounted = json.loads(session["tools"])
    if tool_code is not None:
        if tool_code not in TOOL_REGISTRY:
            raise ValueError(f"工具 {tool_code} 未注册，可用取值：{_available(TOOL_REGISTRY)}")
        if tool_code not in mounted:
            raise ValueError(
                f"角色 {session['character_name']} 未挂载工具 {tool_code}，"
                f"可用取值：{_available(mounted)}"
            )
    if emotion_style is not None and emotion_style not in STYLE_CONFIG:
        raise ValueError(
            f"情感风格 {emotion_style} 不存在，可用取值：{_available(STYLE_CONFIG)}"
        )

    active_tool = tool_code or session["active_tool"]
    style = emotion_style or session["emotion_style"]
    now = _now()
    with connection() as conn:
        conn.execute(
            "UPDATE sessions SET active_tool = ?, emotion_style = ?, title = ?, "
            "updated_at = ? WHERE id = ?",
            (active_tool, style, new_title, now, session_id),
        )

    return {
        "id": session_id,
        "character_id": session["character_id"],
        "character_name": session["character_name"],
        "title": new_title,
        "active_tool": active_tool,
        "emotion_style": style,
        "created_at": session["created_at"],
        "updated_at": now,
    }
