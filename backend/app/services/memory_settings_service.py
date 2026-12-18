"""AI 推测配置：按用户 + 角色保存开关、触发间隔、条数、长度与游标。"""

import sqlite3
from datetime import datetime

from app.models.database import connection

DEFAULTS = {"enabled": True, "interval": 5, "max_items": 2, "max_length": 60}
RANGES = {"interval": (1, 20), "max_items": (1, 5), "max_length": (20, 200)}
LABELS = {"interval": "触发间隔", "max_items": "抽取条数", "max_length": "单条长度"}

_SETTING_COLUMNS = (
    "user_id, character_id, enabled, infer_interval, max_items, max_length, "
    "last_inferred_message_id, updated_at"
)

# 接口字段名与数据库列名不完全一致（interval -> infer_interval）
_COLUMN_BY_FIELD = {
    "enabled": "enabled",
    "interval": "infer_interval",
    "max_items": "max_items",
    "max_length": "max_length",
}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _character_visible(conn: sqlite3.Connection, user_id: int, character_id: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM characters WHERE id = ? AND (user_id IS NULL OR user_id = ?)",
        (character_id, user_id),
    ).fetchone()
    return row is not None


def ensure_row(
    conn: sqlite3.Connection, user_id: int, character_id: int
) -> sqlite3.Row:
    """读取配置行，不存在时按默认值创建。"""
    row = conn.execute(
        f"SELECT {_SETTING_COLUMNS} FROM memory_settings "
        "WHERE user_id = ? AND character_id = ?",
        (user_id, character_id),
    ).fetchone()
    if row is not None:
        return row
    conn.execute(
        "INSERT INTO memory_settings "
        "(user_id, character_id, enabled, infer_interval, max_items, max_length, "
        "last_inferred_message_id, updated_at) VALUES (?, ?, 1, ?, ?, ?, 0, ?)",
        (
            user_id,
            character_id,
            DEFAULTS["interval"],
            DEFAULTS["max_items"],
            DEFAULTS["max_length"],
            _now(),
        ),
    )
    return conn.execute(
        f"SELECT {_SETTING_COLUMNS} FROM memory_settings "
        "WHERE user_id = ? AND character_id = ?",
        (user_id, character_id),
    ).fetchone()


def pending_count(
    conn: sqlite3.Connection, user_id: int, character_id: int, cursor: int
) -> int:
    """统计游标之后该角色下的用户发言条数（跨会话累计）。"""
    row = conn.execute(
        "SELECT COUNT(*) FROM messages m JOIN sessions s ON s.id = m.session_id "
        "WHERE s.user_id = ? AND s.character_id = ? AND m.role = 'user' AND m.id > ?",
        (user_id, character_id, cursor),
    ).fetchone()
    return int(row[0])


def _payload(row: sqlite3.Row, pending: int) -> dict:
    enabled = bool(row["enabled"])
    interval = int(row["infer_interval"])
    return {
        "character_id": row["character_id"],
        "enabled": enabled,
        "interval": interval,
        "max_items": int(row["max_items"]),
        "max_length": int(row["max_length"]),
        "pending_count": pending,
        "next_trigger_in": 0 if not enabled else max(0, interval - pending),
    }


def get_settings(user_id: int, character_id: int) -> dict:
    with connection() as conn:
        if not _character_visible(conn, user_id, character_id):
            raise LookupError(f"角色 {character_id} 不存在")
        row = ensure_row(conn, user_id, character_id)
        pending = pending_count(
            conn, user_id, character_id, int(row["last_inferred_message_id"])
        )
        return _payload(row, pending)


def update_settings(user_id: int, character_id: int, changes: dict) -> dict:
    if not changes:
        raise ValueError("至少修改一个设置")

    cleaned: dict[str, int] = {}
    for key, value in changes.items():
        if key == "enabled":
            cleaned["enabled"] = 1 if value else 0
        elif key in RANGES:
            low, high = RANGES[key]
            try:
                number = int(value)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{LABELS[key]}必须是整数") from exc
            if number < low or number > high:
                raise ValueError(f"{LABELS[key]}需在 {low}–{high} 之间")
            cleaned[key] = number
        else:
            raise ValueError(f"不支持的设置项：{key}")

    with connection() as conn:
        if not _character_visible(conn, user_id, character_id):
            raise LookupError(f"角色 {character_id} 不存在")
        ensure_row(conn, user_id, character_id)
        assignments = ", ".join(
            f"{_COLUMN_BY_FIELD[column]} = ?" for column in cleaned
        )
        conn.execute(
            f"UPDATE memory_settings SET {assignments}, updated_at = ? "
            "WHERE user_id = ? AND character_id = ?",
            (*cleaned.values(), _now(), user_id, character_id),
        )
        row = ensure_row(conn, user_id, character_id)
        pending = pending_count(
            conn, user_id, character_id, int(row["last_inferred_message_id"])
        )
        return _payload(row, pending)


def advance_cursor(user_id: int, character_id: int, message_id: int) -> None:
    """推进推测游标；关闭推测或完成一次推测后调用。"""
    with connection() as conn:
        ensure_row(conn, user_id, character_id)
        conn.execute(
            "UPDATE memory_settings SET last_inferred_message_id = ?, updated_at = ? "
            "WHERE user_id = ? AND character_id = ?",
            (message_id, _now(), user_id, character_id),
        )
