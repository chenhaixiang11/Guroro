"""AI 推测记忆：按配置每 N 条用户发言批量抽取稳定信息，失败不影响聊天。"""

import json
import logging
import re

from app.core.config import settings
from app.core.providers import CloudAPIProvider
from app.models.database import connection
from app.services.memory_engine import save_implicit_memories
from app.services.memory_settings_service import (
    advance_cursor,
    ensure_row,
    pending_count,
)

logger = logging.getLogger(__name__)

# 批次文本过短（如只有“你好”）时没有推测价值
MIN_BATCH_LENGTH = 6
MAX_MESSAGE_SNIPPET = 300
MAX_BATCH_CHARS = 3000

PROMPT_TEMPLATE = """你是记忆整理助手。下面按时间顺序列出用户最近的多条发言。
只抽取值得长期记住、且用户已经确定的稳定信息。
可以记录：身份与称呼、已确定的长期目标或计划、持续中的处境、稳定的偏好、明确的重要经历。
不要记录：尚未确定的打算或愿望、对助手的请求、一次性的情绪、天气、闲聊、临时状态，以及密码/证件/住址等敏感信息。
输出 JSON 数组，最多 {max_items} 条，每条格式为 {{"key": "简短标题，不超过 12 字", "value": "一句事实，不超过 {max_length} 字"}}。
没有值得记录的内容就输出 []。只输出 JSON，不要解释。"""


def _strip_code_fence(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text


def parse_inferred(raw: str, max_items: int = 2, max_length: int = 200) -> list[dict]:
    """解析模型返回的 JSON 数组；非法、重复或超限内容忽略。"""
    text = _strip_code_fence(raw)
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end <= start:
        return []
    try:
        data = json.loads(text[start : end + 1])
    except (json.JSONDecodeError, TypeError):
        return []
    if not isinstance(data, list):
        return []

    results: list[dict] = []
    seen: set[str] = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip()
        value = str(item.get("value") or "").strip()
        if not key or not value or len(key) > 40 or len(value) > max_length:
            continue
        if key in seen:
            continue
        seen.add(key)
        results.append({"key": key, "value": value})
        if len(results) >= max_items:
            break
    return results


def infer_batch(
    messages: list[str], max_items: int, max_length: int
) -> list[dict] | None:
    """批量推测；返回 None 表示调用失败（不推进游标），空数组表示正常无结果。"""
    text = "\n".join(
        f"{index}. {message.strip()[:MAX_MESSAGE_SNIPPET]}"
        for index, message in enumerate(messages, start=1)
        if message.strip()
    )[:MAX_BATCH_CHARS]
    if len(text) < MIN_BATCH_LENGTH:
        return []
    if not settings.llm_api_key:
        return None
    try:
        raw = CloudAPIProvider(timeout=10.0, temperature=0.0).generate(
            [
                {
                    "role": "system",
                    "content": PROMPT_TEMPLATE.format(
                        max_items=max_items, max_length=max_length
                    ),
                },
                {"role": "user", "content": text},
            ]
        )
        return parse_inferred(raw, max_items, max_length)
    except Exception as exc:  # 推测失败不能影响正常聊天
        logger.warning("推测记忆失败：%s", exc)
        return None


def infer_after_message(
    user_id: int, character_id: int, current_message_id: int
) -> list[dict]:
    """按配置判断是否触发批量推测；触发时同步返回本次写入的记忆。"""
    with connection() as conn:
        row = ensure_row(conn, user_id, character_id)
        enabled = bool(row["enabled"])
        interval = int(row["infer_interval"])
        max_items = int(row["max_items"])
        max_length = int(row["max_length"])
        cursor = int(row["last_inferred_message_id"])
        rows = []
        if enabled:
            if pending_count(conn, user_id, character_id, cursor) < interval:
                return []
            rows = conn.execute(
                "SELECT m.id, m.content FROM messages m "
                "JOIN sessions s ON s.id = m.session_id "
                "WHERE s.user_id = ? AND s.character_id = ? AND m.role = 'user' "
                "AND m.id > ? ORDER BY m.id DESC LIMIT ?",
                (user_id, character_id, cursor, interval),
            ).fetchall()

    if not enabled:
        # 关闭时游标继续推进，重新开启从当前消息开始计数
        advance_cursor(user_id, character_id, current_message_id)
        return []
    if not rows:
        advance_cursor(user_id, character_id, current_message_id)
        return []

    batch = list(reversed(rows))
    max_message_id = max(int(item["id"]) for item in batch)
    items = infer_batch(
        [item["content"] for item in batch], max_items, max_length
    )
    if items is None:
        return []

    try:
        applied = save_implicit_memories(user_id, character_id, items, max_items)
    except Exception as exc:
        logger.warning("写入推测记忆失败：%s", exc)
        return []
    try:
        advance_cursor(user_id, character_id, max_message_id)
    except Exception as exc:
        logger.warning("推进推测游标失败：%s", exc)
    return applied
