"""角色服务：读取角色列表，更新尾音内容与开关。"""

import json
from functools import lru_cache

from app.models.database import CHARACTER_DIR, connection

MAX_SUFFIX_LENGTH = 20

_CHARACTER_COLUMNS = (
    "id, code, name, persona, catchphrase, reply_suffix, suffix_enabled, "
    "default_style, tools, greeting"
)


@lru_cache(maxsize=1)
def _default_suffixes() -> dict[str, str]:
    """人设卡里的尾音初始值，供前端“恢复默认”使用。"""
    defaults: dict[str, str] = {}
    for file in CHARACTER_DIR.glob("*.json"):
        data = json.loads(file.read_text(encoding="utf-8"))
        defaults[str(data["code"])] = str(data.get("reply_suffix", ""))
    return defaults


@lru_cache(maxsize=None)
def fallback_replies(code: str) -> dict[str, str]:
    """人设卡里的离线兜底句式，供 LocalRuleProvider 使用。"""
    file = CHARACTER_DIR / f"{code}.json"
    if not file.exists():
        return {}
    data = json.loads(file.read_text(encoding="utf-8"))
    return {
        str(intent): str(template)
        for intent, template in data.get("fallback_replies", {}).items()
    }


def _serialize(row) -> dict:
    return {
        "id": row["id"],
        "code": row["code"],
        "name": row["name"],
        "persona": row["persona"],
        "catchphrase": row["catchphrase"],
        "reply_suffix": row["reply_suffix"],
        "default_reply_suffix": _default_suffixes().get(row["code"], ""),
        "suffix_enabled": bool(row["suffix_enabled"]),
        "default_style": row["default_style"],
        "tools": json.loads(row["tools"]),
        "greeting": row["greeting"],
    }


def list_characters() -> list[dict]:
    with connection() as conn:
        rows = conn.execute(
            f"SELECT {_CHARACTER_COLUMNS} FROM characters ORDER BY id"
        ).fetchall()
    return [_serialize(row) for row in rows]


def update_suffix(
    character_id: int,
    reply_suffix: str | None,
    suffix_enabled: bool | None,
) -> dict:
    """修改尾音内容或开关；错误用 LookupError(404) / ValueError(422) 表达。"""
    if reply_suffix is None and suffix_enabled is None:
        raise ValueError("reply_suffix 与 suffix_enabled 至少传一个")
    if reply_suffix is not None:
        reply_suffix = reply_suffix.strip()
        if len(reply_suffix) > MAX_SUFFIX_LENGTH:
            raise ValueError(
                f"reply_suffix 不能超过 {MAX_SUFFIX_LENGTH} 个字符"
            )

    with connection() as conn:
        row = conn.execute(
            f"SELECT {_CHARACTER_COLUMNS} FROM characters WHERE id = ?",
            (character_id,),
        ).fetchone()
        if row is None:
            raise LookupError(f"角色 {character_id} 不存在")

        new_suffix = row["reply_suffix"] if reply_suffix is None else reply_suffix
        new_enabled = (
            row["suffix_enabled"] if suffix_enabled is None else int(suffix_enabled)
        )
        conn.execute(
            "UPDATE characters SET reply_suffix = ?, suffix_enabled = ? WHERE id = ?",
            (new_suffix, new_enabled, character_id),
        )
        updated = conn.execute(
            f"SELECT {_CHARACTER_COLUMNS} FROM characters WHERE id = ?",
            (character_id,),
        ).fetchone()

    return _serialize(updated)
