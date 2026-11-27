"""记忆读取：供会话开场白与聊天上下文注入使用，写入统一由记忆引擎负责。"""

from app.models.database import connection

# 记忆 key → 开场白中的自然表述
MEMORY_PHRASES: dict[str, str] = {
    "favorite_drink": "你喜欢喝{value}",
    "favorite_food": "你喜欢吃{value}",
    "favorite_color": "你喜欢{value}",
    "favorite_animal": "你喜欢{value}",
    "favorite_other": "你喜欢{value}",
    "nickname": "你叫{value}",
    "birthday": "你的生日是{value}",
    "dislike_drink": "你不喜欢喝{value}",
    "dislike_food": "你不喜欢吃{value}",
    "dislike_other": "你不喜欢{value}",
}


def recent_memories(limit: int = 5) -> list[dict]:
    """按 updated_at 倒序取最近若干条记忆。"""
    with connection() as conn:
        rows = conn.execute(
            'SELECT id, "key", value, source, confidence, created_at, updated_at '
            "FROM memories ORDER BY updated_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def describe_memories(memories: list[dict], limit: int = 2) -> str:
    """把记忆转成可读短句，最多取 limit 条，用顿号连接。"""
    phrases = []
    for memory in memories[:limit]:
        template = MEMORY_PHRASES.get(memory["key"])
        if template:
            phrases.append(template.format(value=memory["value"]))
    return "，".join(phrases)
