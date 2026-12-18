"""记忆读取：供会话开场白与聊天上下文注入使用，写入统一由记忆引擎负责。"""

import re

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


def recent_memories(user_id: int, character_id: int, limit: int = 5) -> list[dict]:
    """按 updated_at 倒序取当前用户在该角色下的最近若干条资料/偏好记忆。

    行为规则（kind=rule）不参与“最近 5 条”淘汰，单独由 rule_memories 全量读取。
    """
    with connection() as conn:
        rows = conn.execute(
            'SELECT id, user_id, character_id, "key", value, kind, source, confidence, created_at, updated_at '
            "FROM memories WHERE user_id = ? AND character_id = ? AND kind = 'fact' "
            "ORDER BY updated_at DESC, id DESC LIMIT ?",
            (user_id, character_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def rule_memories(user_id: int, character_id: int) -> list[dict]:
    """取当前用户在该角色下的全部长期行为规则，始终全量注入。"""
    with connection() as conn:
        rows = conn.execute(
            'SELECT id, user_id, character_id, "key", value, kind, source, confidence, created_at, updated_at '
            "FROM memories WHERE user_id = ? AND character_id = ? AND kind = 'rule' "
            "ORDER BY updated_at DESC, id DESC",
            (user_id, character_id),
        ).fetchall()
    return [dict(row) for row in rows]


def describe_rules(memories: list[dict]) -> str:
    """把行为规则转成必须遵守的短句。"""
    return "；".join(f"必须遵守：{memory['value']}" for memory in memories)


# 规则要求“用英语回答”的常见写法；避免“专注英语学习”这类仅在学英语的规则误判
_ENGLISH_RULE = re.compile(
    r"(用|以|使用|说|讲|回答|回复|作答)[^。；;，,]{0,6}(英语|英文|english)"
    r"|(英语|英文|english)[^。；;，,]{0,4}(回答|回复|作答|说话|交流|聊天)"
    r"|(?:in|use|speak|reply\s+in|answer\s+in)\s+english",
    re.IGNORECASE,
)


def wants_english(rules: list[dict]) -> bool:
    """判断行为规则是否要求用英语回答（只认“用英语回答”这类表述）。"""
    for memory in rules:
        text = f"{memory.get('key', '')} {memory.get('value', '')}"
        if _ENGLISH_RULE.search(text):
            return True
    return False


def describe_memories(memories: list[dict], limit: int = 2) -> str:
    """把记忆转成可读短句，最多取 limit 条，用顿号连接。

    固定 key 用自然句式；自由记忆（自定义标题）按「标题：内容」注入，
    让“我是谁”“最近发生的事”“对我的要求”等也能被角色读到。
    """
    phrases = []
    for memory in memories[:limit]:
        template = MEMORY_PHRASES.get(memory["key"])
        if template:
            phrases.append(template.format(value=memory["value"]))
        else:
            phrases.append(f"{memory['key']}：{memory['value']}")
    return "，".join(phrases)
