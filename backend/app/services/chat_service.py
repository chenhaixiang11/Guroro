"""聊天服务：校验会话与消息、注入记忆与上下文、工具路由、统一生成与落库。"""

import json
from datetime import datetime

from app.core.providers import CloudAPIProvider, LocalRuleProvider, ProviderError
from app.core.styles import apply_style
from app.models.database import connection
from app.services.character_voice import (
    dedupe_repetition,
    strip_voice,
    with_reply_suffix,
)
from app.services.memory_engine import extract_and_store
from app.services.memory_inference import infer_after_message
from app.services.memory_service import (
    describe_memories,
    describe_rules,
    recent_memories,
    rule_memories,
    wants_english,
)
from app.services.tool_registry import TOOL_REGISTRY, route_tool

# 多轮上下文最多带最近 10 条消息（约 5 轮）
CONTEXT_MESSAGE_LIMIT = 10
MAX_MESSAGE_LENGTH = 2000


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _load_session(user_id: int, session_id: int) -> dict:
    with connection() as conn:
        row = conn.execute(
            "SELECT s.id, s.character_id, s.active_tool, s.emotion_style, "
            "c.code, c.name, c.persona, c.profile, c.reply_suffix, c.suffix_enabled, c.tools "
            "FROM sessions s JOIN characters c ON c.id = s.character_id "
            "WHERE s.id = ? AND s.user_id = ?",
            (session_id, user_id),
        ).fetchone()
    if row is None:
        raise LookupError(f"会话 {session_id} 不存在")
    return dict(row)


def _build_system_prompt(
    session: dict, memories: list[dict], rules: list[dict]
) -> str:
    prompt = f"你是{session['name']}。人设：{session['persona']}。"
    profile = str(session.get("profile") or "").strip()
    if profile:
        prompt += f"角色设定：{profile}。"
    prompt += (
        "请始终以这个角色身份回复，保持口吻一致，不要自称 AI。"
        "不要复读同一句话、口癖或语气词，不要连续重复相同内容。"
    )
    rule_clause = describe_rules(rules)
    if rule_clause:
        prompt += f"以下是用户设定的长期规则，优先于其他记忆：{rule_clause}。"
    memory_clause = describe_memories(memories, limit=5)
    if memory_clause:
        prompt += f"你记得用户说过：{memory_clause}。"
    return prompt


def _history(session: dict) -> list[dict]:
    """最近上下文；助手历史先剥掉风格句与尾音，避免模型模仿复读。"""
    with connection() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session["id"], CONTEXT_MESSAGE_LIMIT),
        ).fetchall()
    history: list[dict] = []
    for row in reversed(rows):
        content = row["content"]
        if row["role"] == "assistant":
            content = strip_voice(
                content,
                session["reply_suffix"] if session["suffix_enabled"] else "",
            )
        history.append({"role": row["role"], "content": content})
    return history


def _generate(session: dict, messages: list[dict]) -> str:
    """默认走云端 Provider，失败或返回空时回退规则 Provider。"""
    try:
        reply = CloudAPIProvider(
            temperature=0.7, max_tokens=500
        ).generate(messages).strip()
    except ProviderError:
        reply = ""
    if reply:
        return reply
    return LocalRuleProvider(session).generate(messages)


def send_message(user_id: int, session_id: int, message: str) -> dict:
    text = message.strip()
    if not text:
        raise ValueError("message 不能为空")
    if len(text) > MAX_MESSAGE_LENGTH:
        raise ValueError(f"message 不能超过 {MAX_MESSAGE_LENGTH} 个字符")

    session = _load_session(user_id, session_id)

    with connection() as conn:
        previous_user_messages = conn.execute(
            "SELECT COUNT(*) FROM messages WHERE session_id = ? AND role = 'user'",
            (session_id,),
        ).fetchone()[0]
        cursor = conn.execute(
            "INSERT INTO messages (session_id, role, content, tool_code, created_at) "
            "VALUES (?, 'user', ?, NULL, ?)",
            (session_id, text, _now()),
        )
        message_id = int(cursor.lastrowid)
        if previous_user_messages == 0:
            # 首条用户消息作为会话标题
            title = " ".join(text.split())[:20]
            conn.execute(
                "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
                (title, _now(), session_id),
            )

    memory_updated = extract_and_store(text, user_id, session["character_id"])
    rules = rule_memories(user_id, session["character_id"])
    english_reply = wants_english(rules)
    mounted = json.loads(session["tools"])
    tool_code = route_tool(text, mounted, session["active_tool"])
    tool_output = TOOL_REGISTRY[tool_code]["handler"](text)

    if tool_output["answer"]:
        # 确定性工具结果不经模型改写，保证数值与步骤不变
        reply = tool_output["answer"]
        tool_result = tool_output["result"]
    else:
        messages = [
            {"role": "system", "content": _build_system_prompt(
                session,
                recent_memories(user_id, session["character_id"], 5),
                rules,
            )}
        ]
        messages.extend(_history(session))
        reply = _generate(session, messages)
        reply = dedupe_repetition(reply)
        tool_result = {"reply": reply}

    reply = apply_style(
        reply,
        session["emotion_style"],
        limit_length=not bool(tool_output["answer"]),
        english=english_reply,
    )
    reply = with_reply_suffix(
        reply,
        session["reply_suffix"],
        bool(session["suffix_enabled"]) and not english_reply,
    )

    with connection() as conn:
        conn.execute(
            "INSERT INTO messages (session_id, role, content, tool_code, created_at) "
            "VALUES (?, 'assistant', ?, ?, ?)",
            (session_id, reply, tool_code, _now()),
        )
        conn.execute(
            "INSERT INTO tool_calls (session_id, tool_code, params, result, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                session_id,
                tool_code,
                json.dumps(tool_output["params"], ensure_ascii=False),
                json.dumps(tool_result, ensure_ascii=False),
                _now(),
            ),
        )
        conn.execute(
            "UPDATE sessions SET updated_at = ? WHERE id = ?", (_now(), session_id)
        )

    # 按配置触发 AI 推测：默认每 5 条用户发言一次，仅触发时同步等待
    inferred = infer_after_message(user_id, session["character_id"], message_id)
    known_keys = {memory["key"] for memory in memory_updated}
    for memory in inferred:
        if memory["key"] not in known_keys:
            memory_updated.append(memory)

    return {"reply": reply, "tool_code": tool_code, "memory_updated": memory_updated}
