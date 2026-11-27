"""记忆引擎：显式偏好提取、同 key 覆盖写入，以及记忆的查询与删除。

其他模块只能通过本模块读写 memories 表。
"""

import re
from datetime import datetime

from app.models.database import connection

EXPLICIT_CONFIDENCE = 0.9

# 无“喝/吃”动词时，用词表判断偏好指向哪类 key
_DRINKS = (
    "奶茶", "咖啡", "可乐", "果汁", "牛奶", "茶", "汽水", "雪碧", "豆浆",
    "酸奶", "啤酒", "红酒", "饮料", "水",
)
_FOODS = (
    "火锅", "香菜", "面条", "米饭", "蛋糕", "巧克力", "榴莲", "苹果", "香蕉",
    "葡萄", "薯条", "汉堡", "饺子", "包子", "烧烤", "辣条", "零食",
)
_COLORS = (
    "红", "橙", "黄", "绿", "青", "蓝", "紫", "粉", "黑", "白", "灰", "棕", "金",
)
_ANIMALS = (
    "猫", "狗", "兔", "鱼", "鸟", "仓鼠", "熊猫", "狐狸", "鹿", "马", "羊", "猪",
    "牛", "鸡", "鸭", "龙", "青蛙", "鲸", "海豚",
)

_STOP = r"(?:[，。！？,.!?\n]|$)"
_BIRTHDAY = re.compile(r"我的生日是(.+?)" + _STOP)
_NICKNAME = re.compile(r"我叫(.+?)" + _STOP)
_DISLIKE = re.compile(r"我不喜欢(喝|吃)?(.+?)" + _STOP)
_LIKE = re.compile(r"我(?:最|还是)?喜欢(喝|吃)?(.+?)" + _STOP)


def _clean(value: str) -> str:
    return value.strip().strip("，。！？,.!?").strip()[:20]


def _classify(value: str) -> str | None:
    """无动词时按词表判断：颜色 > 动物 > 饮品 > 食物。"""
    if any(word in value for word in _COLORS):
        return "favorite_color"
    if any(word in value for word in _ANIMALS):
        return "favorite_animal"
    if any(word in value for word in _DRINKS):
        return "favorite_drink"
    if any(word in value for word in _FOODS):
        return "favorite_food"
    return None


def _verb_key(verb: str | None, value: str, disliked: bool = False) -> str | None:
    if verb == "喝":
        return "dislike_drink" if disliked else "favorite_drink"
    if verb == "吃":
        return "dislike_food" if disliked else "favorite_food"
    key = _classify(value)
    if disliked:
        if key:
            return {"favorite_drink": "dislike_drink", "favorite_food": "dislike_food"}.get(key)
        return "dislike_other" if _is_preference_value(value) else None
    if key:
        return key
    return "favorite_other" if _is_preference_value(value) else None


def _is_preference_value(value: str) -> bool:
    """词表外的偏好值需至少两个字，且排除代词，避免“我喜欢你”误记。"""
    return len(value) >= 2 and value not in {"你们", "我们", "他们"}


def extract_memories(text: str) -> list[dict]:
    """从一句话里提取显式偏好，同 key 只保留最后一次出现。"""
    found: dict[str, dict] = {}

    def add(key: str | None, value: str) -> None:
        if key and value:
            found.pop(key, None)
            found[key] = {
                "key": key,
                "value": value,
                "source": "explicit",
                "confidence": EXPLICIT_CONFIDENCE,
            }

    for match in _BIRTHDAY.finditer(text):
        add("birthday", _clean(match.group(1)))
    for match in _NICKNAME.finditer(text):
        add("nickname", _clean(match.group(1)))
    for match in _DISLIKE.finditer(text):
        value = _clean(match.group(2))
        add(_verb_key(match.group(1), value, disliked=True), value)
    for match in _LIKE.finditer(text):
        value = _clean(match.group(2))
        add(_verb_key(match.group(1), value), value)

    return list(found.values())


def extract_and_store(text: str) -> list[dict]:
    """提取并写入记忆，同 key 覆盖 value 与 updated_at，保留 created_at。"""
    memories = extract_memories(text)
    if not memories:
        return []

    now = datetime.now().isoformat(timespec="microseconds")
    with connection() as conn:
        for memory in memories:
            conn.execute(
                'INSERT INTO memories ("key", value, source, confidence, created_at, updated_at) '
                "VALUES (?, ?, ?, ?, ?, ?) "
                'ON CONFLICT("key") DO UPDATE SET value = excluded.value, '
                "source = excluded.source, confidence = excluded.confidence, "
                "updated_at = excluded.updated_at",
                (
                    memory["key"],
                    memory["value"],
                    memory["source"],
                    memory["confidence"],
                    now,
                    now,
                ),
            )
    return memories


def list_memories() -> list[dict]:
    with connection() as conn:
        rows = conn.execute(
            'SELECT id, "key", value, source, confidence, created_at, updated_at '
            "FROM memories ORDER BY updated_at DESC, id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def delete_memory(memory_id: int) -> bool:
    with connection() as conn:
        cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return cursor.rowcount > 0


def clear_memories() -> None:
    with connection() as conn:
        conn.execute("DELETE FROM memories")
