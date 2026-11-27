"""SQLite 连接、建表与角色种子数据。"""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.core.config import BACKEND_DIR, settings

CHARACTER_DIR = BACKEND_DIR / "app" / "characters"
CHARACTER_ORDER = ["guga", "doro", "phoebe", "bigfish"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    persona TEXT NOT NULL,
    catchphrase TEXT NOT NULL,
    reply_suffix TEXT NOT NULL DEFAULT '',
    suffix_enabled INTEGER NOT NULL DEFAULT 1,
    default_style TEXT NOT NULL,
    tools TEXT NOT NULL,
    greeting TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    character_id INTEGER NOT NULL,
    active_tool TEXT NOT NULL,
    emotion_style TEXT NOT NULL,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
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

CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    "key" TEXT NOT NULL UNIQUE,
    value TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('explicit', 'implicit')),
    confidence REAL NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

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


def init_db() -> None:
    db_path().parent.mkdir(parents=True, exist_ok=True)
    with connection() as conn:
        conn.executescript(SCHEMA)
        _migrate_characters(conn)
        _seed_characters(conn)


def _migrate_characters(conn: sqlite3.Connection) -> None:
    """老库补上口癖字段；仅在新增字段时用角色卡初始值填充，之后以数据库为准。"""
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(characters)")}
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
                (code, name, persona, catchphrase, reply_suffix, suffix_enabled,
                 default_style, tools, greeting)
            VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?)
            """,
            (
                data["code"],
                data["name"],
                data["persona"],
                data["catchphrase"],
                data.get("reply_suffix", ""),
                data["default_style"],
                json.dumps(data["tools"], ensure_ascii=False),
                data["greeting"],
            ),
        )
