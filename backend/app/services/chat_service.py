"""聊天服务：校验会话与消息、注入记忆与上下文、工具路由、统一生成与落库。"""

import json
from datetime import datetime

from app.core.providers import CloudAPIProvider, LocalRuleProvider, ProviderError
from app.core.styles import apply_style
from app.models.database import connection
from app.services.character_voice import with_reply_suffix
from app.services.memory_engine import extract_and_store
from app.services.memory_service import describe_memories, recent_memories
from app.services.tool_registry import TOOL_REGISTRY, route_tool

# 多轮上下文最多带最近 10 条消息（约 5 轮）
CONTEXT_MESSAGE_LIMIT = 10


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _load_session(session_id: int) -> dict:
    with connection() as conn:
        row = conn.execute(
            "SELECT s.id, s.active_tool, s.emotion_style, "
            "c.code, c.name, c.persona, c.reply_suffix, c.suffix_enabled, c.tools "
            "FROM sessions s JOIN characters c ON c.id = s.character_id "
            "WHERE s.id = ?",
            (session_id,),
        ).fetchone()
    if row is None:
        raise LookupError(f"会话 {session_id} 不存在")
    return dict(row)


def _build_system_prompt(session: dict, memories: list[dict]) -> str:
    prompt = (
        f"你是{session['name']}。人设：{session['persona']}。"
        "请始终以这个角色身份回复，保持口吻一致，不要自称 AI。"
    )
    memory_clause = describe_memories(memories, limit=5)
    if memory_clause:
        prompt += f"你记得用户说过：{memory_clause}。"
    return prompt


def _history(session_id: int) -> list[dict]:
    with connection() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, CONTEXT_MESSAGE_LIMIT),
        ).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]


def _generate(session: dict, messages: list[dict]) -> str:
    """默认走云端 Provider，失败或返回空时回退规则 Provider。"""
    try:
        reply = CloudAPIProvider().generate(messages).strip()
    except ProviderError:
        reply = ""
    if reply:
        return reply
    return LocalRuleProvider(session).generate(messages)


def send_message(session_id: int, message: str) -> dict:
    text = message.strip()
    if not text:
        raise ValueError("message 不能为空")

    session = _load_session(session_id)

    with connection() as conn:
        conn.execute(
            "INSERT INTO messages (session_id, role, content, tool_code, created_at) "
            "VALUES (?, 'user', ?, NULL, ?)",
            (session_id, text, _now()),
        )

    memory_updated = extract_and_store(text)
    mounted = json.loads(session["tools"])
    tool_code = route_tool(text, mounted, session["active_tool"])
    tool_output = TOOL_REGISTRY[tool_code]["handler"](text)

    if tool_output["answer"]:
        # 确定性工具结果不经模型改写，保证数值与步骤不变
        reply = tool_output["answer"]
        tool_result = tool_output["result"]
    else:
        messages = [
            {"role": "system", "content": _build_system_prompt(session, recent_memories(5))}
        ]
        messages.extend(_history(session_id))
        reply = _generate(session, messages)
        tool_result = {"reply": reply}

    reply = apply_style(
        reply, session["emotion_style"], limit_length=not bool(tool_output["answer"])
    )
    reply = with_reply_suffix(
        reply, session["reply_suffix"], bool(session["suffix_enabled"])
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

    return {"reply": reply, "tool_code": tool_code, "memory_updated": memory_updated}
