"""SQLite 连接、建表与角色种子数据。"""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.core.config import BACKEND_DIR, settings

CHARACTER_DIR = BACKEND_DIR / "app" / "characters"
CHARACTER_ORDER = ["guga", "doro", "phoebe", "bigfish"]

# 记忆表 DDL 同时用于新建与老库迁移，避免两处结构漂移
MEMORIES_DDL = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    character_id INTEGER NOT NULL,
    "key" TEXT NOT NULL,
    value TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'fact' CHECK (kind IN ('fact', 'rule')),
    source TEXT NOT NULL CHECK (source IN ('explicit', 'implicit')),
    confidence REAL NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (user_id, character_id, "key"),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
);
"""

# AI 推测配置：按用户 + 角色保存触发间隔、条数、长度与游标
MEMORY_SETTINGS_DDL = """
CREATE TABLE IF NOT EXISTS memory_settings (
    user_id INTEGER NOT NULL,
    character_id INTEGER NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    infer_interval INTEGER NOT NULL DEFAULT 5,
    max_items INTEGER NOT NULL DEFAULT 2,
    max_length INTEGER NOT NULL DEFAULT 60,
    last_inferred_message_id INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, character_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
);
"""

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    nickname TEXT,
    is_admin INTEGER NOT NULL DEFAULT 0,
    token_version INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    persona TEXT NOT NULL,
    profile TEXT NOT NULL DEFAULT '',
    catchphrase TEXT NOT NULL,
    reply_suffix TEXT NOT NULL DEFAULT '',
    suffix_enabled INTEGER NOT NULL DEFAULT 1,
    default_style TEXT NOT NULL,
    tools TEXT NOT NULL,
    greeting TEXT NOT NULL,
    avatar_path TEXT NOT NULL DEFAULT '',
    user_id INTEGER,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    character_id INTEGER NOT NULL,
    active_tool TEXT NOT NULL,
    emotion_style TEXT NOT NULL,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    tool_code TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
""" + MEMORIES_DDL + MEMORY_SETTINGS_DDL + """
CREATE TABLE IF NOT EXISTS tool_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    tool_code TEXT NOT NULL,
    params TEXT NOT NULL,
    result TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
"""

# 按查询路径建索引：用户隔离、角色隔离、会话列表倒序、消息与工具调用按会话读取
INDEXES = """
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_character ON sessions(character_id);
CREATE INDEX IF NOT EXISTS idx_sessions_updated ON sessions(updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_memories_user ON memories(user_id);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, created_at);
CREATE INDEX IF NOT EXISTS idx_tool_calls_session ON tool_calls(session_id, created_at);
"""


def db_path() -> Path:
    """相对路径按 backend 目录解析，测试可通过 DATABASE_PATH 指到临时库。"""
    path = Path(settings.database_path)
    return path if path.is_absolute() else BACKEND_DIR / path


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(default_user_id: int = 1) -> None:
    """建表 → 迁移老库 → 补索引 → 写入内置角色，可重复执行。

    迁移期间关闭外键：老库补 NOT NULL 的 user_id 时默认用户可能尚未注册，
    先写入默认值，迁移结束后再恢复约束。
    """
    db_path().parent.mkdir(parents=True, exist_ok=True)
    with connection() as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.executescript(SCHEMA)
        _migrate_users(conn)
        _migrate_characters(conn)
        _migrate_sessions(conn, default_user_id)
        _migrate_memories(conn, default_user_id)
        _migrate_memory_kind(conn)
        conn.executescript(INDEXES)
        _seed_characters(conn)
        conn.execute("PRAGMA foreign_keys = ON")


def _migrate_users(conn: sqlite3.Connection) -> None:
    """老库补管理员标记与 token 版本号，默认全部为普通用户。"""
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(users)")}
    if "is_admin" not in columns:
        conn.execute(
            "ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0"
        )
    if "token_version" not in columns:
        conn.execute(
            "ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0"
        )


def _migrate_characters(conn: sqlite3.Connection) -> None:
    """老库补上口癖、设定全文、头像与归属字段；仅在新增口癖字段时用角色卡初始值填充。"""
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(characters)")}
    if "user_id" not in columns:
        conn.execute(
            "ALTER TABLE characters ADD COLUMN user_id INTEGER "
            "REFERENCES users(id) ON DELETE CASCADE"
        )
    profile_added = "profile" not in columns
    if profile_added:
        conn.execute(
            "ALTER TABLE characters ADD COLUMN profile TEXT NOT NULL DEFAULT ''"
        )
    added = False
    if "reply_suffix" not in columns:
        conn.execute(
            "ALTER TABLE characters ADD COLUMN reply_suffix TEXT NOT NULL DEFAULT ''"
        )
        added = True
    if "suffix_enabled" not in columns:
        conn.execute(
            "ALTER TABLE characters ADD COLUMN suffix_enabled INTEGER NOT NULL DEFAULT 1"
        )
        added = True
    if "avatar_path" not in columns:
        conn.execute(
            "ALTER TABLE characters ADD COLUMN avatar_path TEXT NOT NULL DEFAULT ''"
        )
    if profile_added:
        # 只在首次补设定全文字段时回填，之后管理员清空不再被覆盖
        _backfill_profiles(conn)
    if not added:
        return

    for code in CHARACTER_ORDER:
        file = CHARACTER_DIR / f"{code}.json"
        if not file.exists():
            continue
        data = json.loads(file.read_text(encoding="utf-8"))
        conn.execute(
            "UPDATE characters SET reply_suffix = ? WHERE code = ? AND reply_suffix = ''",
            (data.get("reply_suffix", ""), code),
        )


def _migrate_sessions(conn: sqlite3.Connection, default_user_id: int) -> None:
    """老库会话归到默认用户名下；SQLite 加 NOT NULL 列必须带默认值。"""
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(sessions)")}
    if "user_id" in columns:
        return
    conn.execute(
        f"ALTER TABLE sessions ADD COLUMN user_id INTEGER NOT NULL "
        f"DEFAULT {int(default_user_id)}"
    )


def _migrate_memories(conn: sqlite3.Connection, default_user_id: int) -> None:
    """老库记忆补齐 user_id 并换成 UNIQUE(user_id, character_id, key)。

    兼容两种历史结构：没有 character_id 的全局表，以及有 character_id
    但没有 user_id 的按角色表；存量数据统一归到 default_user_id。
    """
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(memories)")}
    if "user_id" in columns:
        return

    has_character = "character_id" in columns
    first = conn.execute("SELECT id FROM characters ORDER BY id LIMIT 1").fetchone()
    conn.execute("ALTER TABLE memories RENAME TO memories_legacy")
    conn.execute(MEMORIES_DDL)
    if has_character:
        conn.execute(
            'INSERT INTO memories (user_id, character_id, "key", value, kind, source, confidence, created_at, updated_at) '
            'SELECT ?, character_id, "key", value, \'fact\', source, confidence, created_at, updated_at FROM memories_legacy',
            (default_user_id,),
        )
    elif first is not None:
        conn.execute(
            'INSERT INTO memories (user_id, character_id, "key", value, kind, source, confidence, created_at, updated_at) '
            'SELECT ?, ?, "key", value, \'fact\', source, confidence, created_at, updated_at FROM memories_legacy',
            (default_user_id, first["id"]),
        )
    conn.execute("DROP TABLE memories_legacy")


def _migrate_memory_kind(conn: sqlite3.Connection) -> None:
    """老库记忆补类型列，存量记忆一律视为资料/偏好。"""
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(memories)")}
    if "kind" in columns:
        return
    conn.execute(
        "ALTER TABLE memories ADD COLUMN kind TEXT NOT NULL DEFAULT 'fact' "
        "CHECK (kind IN ('fact', 'rule'))"
    )


def _seed_characters(conn: sqlite3.Connection) -> None:
    exists = conn.execute("SELECT COUNT(*) FROM characters").fetchone()[0]
    if exists:
        return
    for code in CHARACTER_ORDER:
        file = CHARACTER_DIR / f"{code}.json"
        data = json.loads(file.read_text(encoding="utf-8"))
        conn.execute(
            """
            INSERT INTO characters
                (code, name, persona, profile, catchphrase, reply_suffix, suffix_enabled,
                 default_style, tools, greeting)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
            """,
            (
                data["code"],
                data["name"],
                data["persona"],
                data.get("profile", ""),
                data["catchphrase"],
                data.get("reply_suffix", ""),
                data["default_style"],
                json.dumps(data["tools"], ensure_ascii=False),
                data["greeting"],
            ),
        )


def _backfill_profiles(conn: sqlite3.Connection) -> None:
    """内置角色设定全文为空时用角色卡回填；管理员改过的非空内容不覆盖。"""
    for code in CHARACTER_ORDER:
        file = CHARACTER_DIR / f"{code}.json"
        if not file.exists():
            continue
        data = json.loads(file.read_text(encoding="utf-8"))
        profile = str(data.get("profile", "")).strip()
        if not profile:
            continue
        conn.execute(
            "UPDATE characters SET profile = ? "
            "WHERE code = ? AND user_id IS NULL AND (profile IS NULL OR profile = '')",
            (profile, code),
        )
