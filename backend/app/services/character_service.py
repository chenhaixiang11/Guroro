"""角色服务：读取、创建、编辑、删除角色，以及头像与尾音。"""

import json
from functools import lru_cache
from urllib.parse import quote
from uuid import uuid4

from app.core.styles import STYLE_CONFIG
from app.models.database import CHARACTER_DIR, connection
from app.services import avatar_service
from app.services.tool_registry import TOOL_REGISTRY

MAX_SUFFIX_LENGTH = 20
MAX_NAME_LENGTH = 12
MAX_PERSONA_LENGTH = 120
MAX_PROFILE_LENGTH = 2000
MAX_CATCHPHRASE_LENGTH = 20
MAX_GREETING_LENGTH = 100

_SELECT = """
SELECT c.id, c.code, c.name, c.persona, c.profile, c.catchphrase, c.reply_suffix,
       c.suffix_enabled, c.default_style, c.tools, c.greeting, c.avatar_path,
       c.user_id,
       (SELECT COUNT(*) FROM sessions s
         WHERE s.character_id = c.id AND s.user_id = ?) AS session_count,
       (SELECT COUNT(*) FROM memories m
         WHERE m.character_id = c.id AND m.user_id = ?) AS memory_count
FROM characters c
"""


class ConflictError(Exception):
    """角色仍有会话或记忆，拒绝删除（对应 409）。"""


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
    avatar_url = None
    if row["avatar_path"]:
        avatar_url = (
            f"/api/characters/{row['id']}/avatar?file={quote(row['avatar_path'])}"
        )
    return {
        "id": row["id"],
        "code": row["code"],
        "name": row["name"],
        "persona": row["persona"],
        "profile": row["profile"],
        "catchphrase": row["catchphrase"],
        "reply_suffix": row["reply_suffix"],
        "default_reply_suffix": _default_suffixes().get(row["code"], ""),
        "suffix_enabled": bool(row["suffix_enabled"]),
        "default_style": row["default_style"],
        "tools": json.loads(row["tools"]),
        "greeting": row["greeting"],
        "avatar_url": avatar_url,
        "is_builtin": row["user_id"] is None,
        "session_count": row["session_count"],
        "memory_count": row["memory_count"],
    }


def _fetch(conn, user_id: int, character_id: int, allow_builtin: bool = False):
    """按 id 取角色；默认只命中本人自定义角色，allow_builtin 时内置角色也可命中。"""
    if allow_builtin:
        return conn.execute(
            _SELECT + " WHERE c.id = ? AND (c.user_id = ? OR c.user_id IS NULL)",
            (user_id, user_id, character_id, user_id),
        ).fetchone()
    return conn.execute(
        _SELECT + " WHERE c.id = ? AND c.user_id = ?",
        (user_id, user_id, character_id, user_id),
    ).fetchone()


def list_characters(user_id: int) -> list[dict]:
    """内置角色 + 当前用户的自定义角色。"""
    with connection() as conn:
        rows = conn.execute(
            _SELECT + " WHERE c.user_id IS NULL OR c.user_id = ? ORDER BY c.id",
            (user_id, user_id, user_id),
        ).fetchall()
    return [_serialize(row) for row in rows]


def _clean_text(value, field: str, max_length: int, required: bool = False) -> str:
    text = str(value if value is not None else "").strip()
    if required and not text:
        raise ValueError(f"{field}不能为空")
    if len(text) > max_length:
        raise ValueError(f"{field}不能超过 {max_length} 字")
    return text


def _clean_tools(tools) -> list[str]:
    cleaned: list[str] = []
    for code in tools or []:
        code = str(code)
        if code not in cleaned:
            cleaned.append(code)
    if not cleaned:
        raise ValueError("至少挂载一个工具")
    unknown = [code for code in cleaned if code not in TOOL_REGISTRY]
    if unknown:
        raise ValueError(f"未注册的工具：{'、'.join(unknown)}")
    return cleaned


def _clean_style(style) -> str:
    style = str(style or "").strip()
    if style not in STYLE_CONFIG:
        available = "、".join(STYLE_CONFIG)
        raise ValueError(f"情感风格 {style} 不存在，可用：{available}")
    return style


def _clean_fields(data: dict) -> dict:
    """校验并整理可编辑字段；只返回实际传入的字段。"""
    changes: dict = {}
    if "name" in data:
        changes["name"] = _clean_text(data["name"], "名字", MAX_NAME_LENGTH, True)
    if "persona" in data:
        changes["persona"] = _clean_text(
            data["persona"], "人设", MAX_PERSONA_LENGTH, True
        )
    if "profile" in data:
        changes["profile"] = _clean_text(
            data["profile"], "设定全文", MAX_PROFILE_LENGTH
        )
    if "catchphrase" in data:
        changes["catchphrase"] = _clean_text(
            data["catchphrase"], "口头禅", MAX_CATCHPHRASE_LENGTH
        )
    if "greeting" in data:
        changes["greeting"] = _clean_text(
            data["greeting"], "开场白", MAX_GREETING_LENGTH
        )
    if "default_style" in data:
        changes["default_style"] = _clean_style(data["default_style"])
    if "tools" in data:
        changes["tools"] = json.dumps(_clean_tools(data["tools"]), ensure_ascii=False)
    if "reply_suffix" in data:
        changes["reply_suffix"] = _clean_text(
            data["reply_suffix"], "尾音", MAX_SUFFIX_LENGTH
        )
    if "suffix_enabled" in data:
        changes["suffix_enabled"] = int(bool(data["suffix_enabled"]))
    return changes


def create_character(user_id: int, data: dict) -> dict:
    """新增当前用户的自定义角色；code 由服务端生成。"""
    changes = _clean_fields(data)
    if "name" not in changes or "persona" not in changes:
        raise ValueError("名字与人设不能为空")
    if "tools" not in changes:
        raise ValueError("至少挂载一个工具")
    code = f"custom_{uuid4().hex[:8]}"
    avatar = data.get("avatar")

    with connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO characters
                (code, name, persona, profile, catchphrase, reply_suffix, suffix_enabled,
                 default_style, tools, greeting, avatar_path, user_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?)
            """,
            (
                code,
                changes["name"],
                changes["persona"],
                changes.get("profile", ""),
                changes.get("catchphrase", ""),
                changes.get("reply_suffix", ""),
                changes.get("suffix_enabled", 1),
                changes.get("default_style", "gentle"),
                changes["tools"],
                changes.get("greeting", ""),
                user_id,
            ),
        )
        character_id = int(cursor.lastrowid)
        if avatar:
            filename = avatar_service.save_avatar(character_id, str(avatar))
            conn.execute(
                "UPDATE characters SET avatar_path = ? WHERE id = ?",
                (filename, character_id),
            )
        row = _fetch(conn, user_id, character_id)
    return _serialize(row)


def update_character(
    user_id: int,
    character_id: int,
    data: dict,
    allow_builtin: bool = False,
) -> dict:
    """编辑角色；默认只允许本人的自定义角色，allow_builtin 时管理员可改内置角色。"""
    if not data:
        raise ValueError("至少传入一个字段")
    changes = _clean_fields(data)
    avatar = data.get("avatar")
    old_avatar = ""
    updated = None
    is_builtin = False

    with connection() as conn:
        row = _fetch(conn, user_id, character_id, allow_builtin)
        if row is None:
            raise LookupError(f"角色 {character_id} 不存在")
        is_builtin = row["user_id"] is None
        old_avatar = row["avatar_path"]
        if avatar:
            changes["avatar_path"] = avatar_service.save_avatar(
                character_id, str(avatar)
            )
        if changes:
            assignments = ", ".join(f"{column} = ?" for column in changes)
            if is_builtin:
                conn.execute(
                    f"UPDATE characters SET {assignments} WHERE id = ? AND user_id IS NULL",
                    (*changes.values(), character_id),
                )
            else:
                conn.execute(
                    f"UPDATE characters SET {assignments} WHERE id = ? AND user_id = ?",
                    (*changes.values(), character_id, user_id),
                )
        updated = _fetch(conn, user_id, character_id, allow_builtin)

    if avatar and old_avatar:
        avatar_service.delete_avatar(old_avatar)
    return _serialize(updated)


def update_suffix(
    user_id: int,
    character_id: int,
    reply_suffix: str | None,
    suffix_enabled: bool | None,
    allow_builtin: bool = False,
) -> dict:
    """兼容原尾音接口：只更新尾音内容或开关。"""
    changes: dict = {}
    if reply_suffix is not None:
        changes["reply_suffix"] = reply_suffix
    if suffix_enabled is not None:
        changes["suffix_enabled"] = suffix_enabled
    return update_character(user_id, character_id, changes, allow_builtin)


def delete_character(user_id: int, character_id: int) -> None:
    """删除本人的自定义角色；仍有会话或记忆时抛 ConflictError。"""
    with connection() as conn:
        row = _fetch(conn, user_id, character_id)
        if row is None:
            raise LookupError(f"角色 {character_id} 不存在")
        if row["session_count"] or row["memory_count"]:
            raise ConflictError(
                f"角色还有 {row['session_count']} 个会话、"
                f"{row['memory_count']} 条记忆，请先清理后再删除"
            )
        avatar = row["avatar_path"]
        conn.execute(
            "DELETE FROM characters WHERE id = ? AND user_id = ?",
            (character_id, user_id),
        )
    if avatar:
        avatar_service.delete_avatar(avatar)


def get_avatar(user_id: int, character_id: int) -> tuple:
    """返回角色头像：内置角色全体可见，自定义角色仅本人可见；无头像抛 LookupError。"""
    with connection() as conn:
        row = conn.execute(
            "SELECT avatar_path, user_id FROM characters WHERE id = ?",
            (character_id,),
        ).fetchone()
    if row is None or not row["avatar_path"]:
        raise LookupError("该角色没有头像")
    if row["user_id"] is not None and row["user_id"] != user_id:
        raise LookupError("该角色没有头像")
    return avatar_service.avatar_file(row["avatar_path"])
