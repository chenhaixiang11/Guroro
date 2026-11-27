"""骨架阶段接口：健康检查、角色列表、工具与风格列表。"""

import json

from fastapi import APIRouter

from app.core.styles import STYLE_CONFIG
from app.models.database import connection
from app.services.tool_registry import TOOL_REGISTRY

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/api/characters")
def list_characters() -> list[dict]:
    with connection() as conn:
        rows = conn.execute(
            "SELECT id, code, name, persona, catchphrase, default_style, tools, greeting "
            "FROM characters ORDER BY id"
        ).fetchall()
    return [
        {
            "id": row["id"],
            "code": row["code"],
            "name": row["name"],
            "persona": row["persona"],
            "catchphrase": row["catchphrase"],
            "default_style": row["default_style"],
            "tools": json.loads(row["tools"]),
            "greeting": row["greeting"],
        }
        for row in rows
    ]


@router.get("/api/tools")
def list_tools() -> dict:
    return {
        "tools": list(TOOL_REGISTRY.values()),
        "styles": [
            {"code": style["code"], "name": style["name"]}
            for style in STYLE_CONFIG.values()
        ],
    }
