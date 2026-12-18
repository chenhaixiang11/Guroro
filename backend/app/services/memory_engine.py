"""记忆引擎：按角色隔离的显式偏好提取、增删改查与同 key 覆盖写入。

其他模块只能通过本模块读写 memories 表。
"""

import re
from datetime import datetime

from app.models.database import connection

EXPLICIT_CONFIDENCE = 0.9
IMPLICIT_CONFIDENCE = 0.6
MAX_KEY_LENGTH = 40
# 自由记忆（我是谁、最近发生的事、对我的要求等）需要更长的正文
MAX_VALUE_LENGTH = 200
_SOURCES = {"explicit", "implicit"}
# fact 资料/偏好（含自动提取）；rule 长期行为规则，始终注入
_KINDS = {"fact", "rule"}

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


def _now() -> str:
    return datetime.now().isoformat(timespec="microseconds")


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


def _is_preference_value(value: str) -> bool:
    """词表外的偏好值需至少两个字，且排除代词，避免“我喜欢你”误记。"""
    return len(value) >= 2 and value not in {"你们", "我们", "他们"}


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


def extract_and_store(text: str, user_id: int, character_id: int) -> list[dict]:
    """提取并写入当前用户在该角色下的记忆，同用户同角色同 key 覆盖。"""
    memories = extract_memories(text)
    if not memories:
        return []

    now = _now()
    applied: list[dict] = []
    with connection() as conn:
        for memory in memories:
            cursor = conn.execute(
                'INSERT INTO memories (user_id, character_id, "key", value, kind, source, confidence, created_at, updated_at) '
                "VALUES (?, ?, ?, ?, 'fact', ?, ?, ?, ?) "
                'ON CONFLICT(user_id, character_id, "key") DO UPDATE SET value = excluded.value, '
                "source = excluded.source, confidence = excluded.confidence, "
                "updated_at = excluded.updated_at WHERE memories.kind = 'fact'",
                (
                    user_id,
                    character_id,
                    memory["key"],
                    memory["value"],
                    memory["source"],
                    memory["confidence"],
                    now,
                    now,
                ),
            )
            # 同名规则不参与自动提取覆盖，只有真正写入/更新的才算本次记忆变化
            if cursor.rowcount:
                applied.append(memory)
    return applied


def save_implicit_memories(
    user_id: int, character_id: int, items: list[dict], limit: int = 2
) -> list[dict]:
    """保存 AI 推测记忆：kind=fact、source=implicit、置信度 0.6。

    推测不覆盖用户明确告知的记忆（source=explicit），也不覆盖行为规则；
    同 key 的多次推测以最新一次为准。返回真正写入/更新的条目。
    """
    applied: list[dict] = []
    now = _now()
    with connection() as conn:
        if not _character_visible(conn, user_id, character_id):
            return []
        for item in items[:limit]:
            try:
                changes = _clean_memory_fields(
                    {
                        "key": item.get("key"),
                        "value": item.get("value"),
                        "kind": "fact",
                        "source": "implicit",
                        "confidence": IMPLICIT_CONFIDENCE,
                    },
                    require_all=True,
                )
            except ValueError:
                continue
            cursor = conn.execute(
                'INSERT INTO memories (user_id, character_id, "key", value, kind, source, confidence, created_at, updated_at) '
                "VALUES (?, ?, ?, ?, 'fact', 'implicit', ?, ?, ?) "
                'ON CONFLICT(user_id, character_id, "key") DO UPDATE SET value = excluded.value, '
                "confidence = excluded.confidence, updated_at = excluded.updated_at "
                "WHERE memories.kind = 'fact' AND memories.source != 'explicit'",
                (
                    user_id,
                    character_id,
                    changes["key"],
                    changes["value"],
                    changes["confidence"],
                    now,
                    now,
                ),
            )
            if cursor.rowcount:
                applied.append(
                    {
                        "key": changes["key"],
                        "value": changes["value"],
                        "source": "implicit",
                        "confidence": changes["confidence"],
                    }
                )
    return applied


_MEMORY_COLUMNS = (
    'id, user_id, character_id, "key", value, kind, source, confidence, created_at, updated_at'
)


def list_memories(
    user_id: int, character_id: int | None = None, kind: str | None = None
) -> list[dict]:
    sql = f"SELECT {_MEMORY_COLUMNS} FROM memories WHERE user_id = ?"
    params: tuple = (user_id,)
    if character_id is not None:
        sql += " AND character_id = ?"
        params += (character_id,)
    if kind is not None:
        if kind not in _KINDS:
            raise ValueError("kind 只能是 fact 或 rule")
        sql += " AND kind = ?"
        params += (kind,)
    sql += " ORDER BY updated_at DESC, id DESC"
    with connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def _clean_memory_fields(data: dict, require_all: bool) -> dict:
    changes: dict = {}
    if "key" in data or require_all:
        key = str(data.get("key") or "").strip()
        if not key:
            raise ValueError("记忆 key 不能为空")
        if len(key) > MAX_KEY_LENGTH:
            raise ValueError(f"记忆 key 不能超过 {MAX_KEY_LENGTH} 字符")
        changes["key"] = key
    if "value" in data or require_all:
        value = str(data.get("value") or "").strip()
        if not value:
            raise ValueError("记忆内容不能为空")
        if len(value) > MAX_VALUE_LENGTH:
            raise ValueError(f"记忆内容不能超过 {MAX_VALUE_LENGTH} 字符")
        changes["value"] = value
    if "source" in data:
        source = str(data["source"])
        if source not in _SOURCES:
            raise ValueError("source 只能是 explicit 或 implicit")
        changes["source"] = source
    if "kind" in data:
        kind = str(data["kind"])
        if kind not in _KINDS:
            raise ValueError("kind 只能是 fact 或 rule")
        changes["kind"] = kind
    if "confidence" in data:
        try:
            confidence = float(data["confidence"])
        except (TypeError, ValueError) as exc:
            raise ValueError("confidence 必须是 0–1 的数字") from exc
        if not 0 <= confidence <= 1:
            raise ValueError("confidence 必须在 0 到 1 之间")
        changes["confidence"] = confidence
    return changes


def _character_visible(conn, user_id: int, character_id: int) -> bool:
    """内置角色全员可见，自定义角色仅创建者可见。"""
    row = conn.execute(
        "SELECT 1 FROM characters WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
        (character_id, user_id),
    ).fetchone()
    return row is not None


def create_memory(
    user_id: int,
    character_id: int,
    key: str,
    value: str,
    kind: str = "fact",
    source: str = "explicit",
    confidence: float = EXPLICIT_CONFIDENCE,
) -> dict:
    """新增记忆；同一用户同一角色下 key 重复时抛 ValueError。"""
    changes = _clean_memory_fields(
        {
            "key": key,
            "value": value,
            "kind": kind,
            "source": source,
            "confidence": confidence,
        },
        require_all=True,
    )
    now = _now()
    with connection() as conn:
        if not _character_visible(conn, user_id, character_id):
            raise LookupError(f"角色 {character_id} 不存在")
        try:
            cursor = conn.execute(
                'INSERT INTO memories (user_id, character_id, "key", value, kind, source, confidence, created_at, updated_at) '
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    user_id,
                    character_id,
                    changes["key"],
                    changes["value"],
                    changes["kind"],
                    changes["source"],
                    changes["confidence"],
                    now,
                    now,
                ),
            )
        except Exception as exc:
            if "UNIQUE" in str(exc):
                raise ValueError("当前角色已有同名记忆，请直接编辑那条记忆") from exc
            raise
        row = conn.execute(
            f"SELECT {_MEMORY_COLUMNS} FROM memories WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    return dict(row)


def update_memory(user_id: int, memory_id: int, data: dict) -> dict:
    """修改本人记忆；非本人记忆按不存在处理，key 冲突时抛 ValueError。"""
    if not data:
        raise ValueError("至少传入一个字段")
    changes = _clean_memory_fields(data, require_all=False)
    if not changes:
        raise ValueError("没有可修改的字段")
    changes["updated_at"] = _now()
    with connection() as conn:
        row = conn.execute(
            f"SELECT {_MEMORY_COLUMNS} FROM memories WHERE id = ? AND user_id = ?",
            (memory_id, user_id),
        ).fetchone()
        if row is None:
            raise LookupError(f"记忆 {memory_id} 不存在")
        assignments = ", ".join(f'"{column}" = ?' if column == "key" else f"{column} = ?" for column in changes)
        try:
            conn.execute(
                f"UPDATE memories SET {assignments} WHERE id = ? AND user_id = ?",
                (*changes.values(), memory_id, user_id),
            )
        except Exception as exc:
            if "UNIQUE" in str(exc):
                raise ValueError("当前角色已有同名记忆") from exc
            raise
        updated = conn.execute(
            f"SELECT {_MEMORY_COLUMNS} FROM memories WHERE id = ?", (memory_id,)
        ).fetchone()
    return dict(updated)


def delete_memory(user_id: int, memory_id: int) -> bool:
    with connection() as conn:
        cursor = conn.execute(
            "DELETE FROM memories WHERE id = ? AND user_id = ?",
            (memory_id, user_id),
        )
        return cursor.rowcount > 0


def clear_memories(user_id: int, character_id: int | None = None) -> None:
    with connection() as conn:
        if character_id is None:
            conn.execute("DELETE FROM memories WHERE user_id = ?", (user_id,))
        else:
            conn.execute(
                "DELETE FROM memories WHERE user_id = ? AND character_id = ?",
                (user_id, character_id),
            )
