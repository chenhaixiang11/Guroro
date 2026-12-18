"""接口层：健康检查、角色与工具列表、会话创建。"""

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.core.styles import STYLE_CONFIG
from app.services import (
    avatar_service,
    character_service,
    chat_service,
    memory_engine,
    memory_settings_service,
    session_service,
)
from app.services.tool_registry import public_tools

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/api/characters")
def list_characters(user: dict = Depends(get_current_user)) -> list[dict]:
    return character_service.list_characters(user["id"])


class CharacterCreate(BaseModel):
    name: str
    persona: str
    profile: str = ""
    catchphrase: str = ""
    greeting: str = ""
    default_style: str = "gentle"
    tools: list[str]
    reply_suffix: str = ""
    suffix_enabled: bool = True
    avatar: str | None = None


class CharacterUpdate(BaseModel):
    name: str | None = None
    persona: str | None = None
    profile: str | None = None
    catchphrase: str | None = None
    greeting: str | None = None
    default_style: str | None = None
    tools: list[str] | None = None
    reply_suffix: str | None = None
    suffix_enabled: bool | None = None
    avatar: str | None = None


def _character_error(exc: Exception) -> HTTPException:
    if isinstance(exc, avatar_service.AvatarTooLarge):
        return HTTPException(status_code=413, detail=str(exc))
    if isinstance(exc, avatar_service.AvatarFormatError):
        return HTTPException(status_code=415, detail=str(exc))
    return HTTPException(status_code=422, detail=str(exc))


@router.post("/api/characters", status_code=201)
def create_character(
    payload: CharacterCreate, user: dict = Depends(get_current_user)
) -> dict:
    try:
        return character_service.create_character(
            user["id"], payload.model_dump(exclude_unset=True)
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise _character_error(exc) from exc


@router.patch("/api/characters/{character_id}")
def update_character(
    character_id: int,
    payload: CharacterUpdate,
    user: dict = Depends(get_current_user),
) -> dict:
    try:
        return character_service.update_character(
            user["id"],
            character_id,
            payload.model_dump(exclude_unset=True),
            allow_builtin=bool(user["is_admin"]),
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise _character_error(exc) from exc


@router.delete("/api/characters/{character_id}", status_code=204)
def delete_character(
    character_id: int, user: dict = Depends(get_current_user)
) -> Response:
    try:
        character_service.delete_character(user["id"], character_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except character_service.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return Response(status_code=204)


@router.get("/api/characters/{character_id}/avatar")
def get_character_avatar(
    character_id: int, user: dict = Depends(get_current_user)
):
    try:
        path, media_type = character_service.get_avatar(user["id"], character_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(path, media_type=media_type)


@router.get("/api/tools")
def list_tools(_user: dict = Depends(get_current_user)) -> dict:
    return {
        "tools": public_tools(),
        "styles": [
            {"code": style["code"], "name": style["name"]}
            for style in STYLE_CONFIG.values()
        ],
    }


class SessionCreate(BaseModel):
    character_id: int
    tool_code: str | None = None
    emotion_style: str | None = None


@router.post("/api/sessions", status_code=201)
def create_session(
    payload: SessionCreate, user: dict = Depends(get_current_user)
) -> dict:
    try:
        return session_service.create_session(
            user["id"],
            payload.character_id,
            payload.tool_code,
            payload.emotion_style,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class ChatRequest(BaseModel):
    session_id: int
    message: str


class SessionUpdate(BaseModel):
    tool_code: str | None = None
    emotion_style: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=30)


@router.get("/api/sessions")
def list_sessions(user: dict = Depends(get_current_user)) -> list[dict]:
    return session_service.list_sessions(user["id"])


@router.get("/api/sessions/{session_id}/messages")
def list_messages(
    session_id: int, user: dict = Depends(get_current_user)
) -> list[dict]:
    try:
        return session_service.list_messages(user["id"], session_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/api/sessions/{session_id}")
def update_session(
    session_id: int,
    payload: SessionUpdate,
    user: dict = Depends(get_current_user),
) -> dict:
    try:
        return session_service.update_session(
            user["id"],
            session_id,
            payload.tool_code,
            payload.emotion_style,
            payload.title,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/api/sessions/{session_id}", status_code=204)
def delete_session(
    session_id: int, user: dict = Depends(get_current_user)
) -> Response:
    try:
        session_service.delete_session(user["id"], session_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=204)


@router.post("/api/chat")
def chat(payload: ChatRequest, user: dict = Depends(get_current_user)) -> dict:
    try:
        return chat_service.send_message(
            user["id"], payload.session_id, payload.message
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class MemoryCreate(BaseModel):
    character_id: int
    key: str
    value: str
    kind: str = "fact"
    source: str = "explicit"
    confidence: float = 0.9


class MemoryUpdate(BaseModel):
    key: str | None = None
    value: str | None = None
    kind: str | None = None
    source: str | None = None
    confidence: float | None = None


class MemorySettingsUpdate(BaseModel):
    enabled: bool | None = None
    interval: int | None = Field(default=None, ge=1, le=20)
    max_items: int | None = Field(default=None, ge=1, le=5)
    max_length: int | None = Field(default=None, ge=20, le=200)


@router.get("/api/memories")
def list_memories(
    character_id: int | None = None,
    kind: str | None = None,
    user: dict = Depends(get_current_user),
) -> list[dict]:
    try:
        return memory_engine.list_memories(user["id"], character_id, kind)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/memories", status_code=201)
def create_memory(
    payload: MemoryCreate, user: dict = Depends(get_current_user)
) -> dict:
    try:
        return memory_engine.create_memory(
            user["id"],
            payload.character_id,
            payload.key,
            payload.value,
            kind=payload.kind,
            source=payload.source,
            confidence=payload.confidence,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/api/memories/settings")
def get_memory_settings(
    character_id: int, user: dict = Depends(get_current_user)
) -> dict:
    try:
        return memory_settings_service.get_settings(user["id"], character_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/api/memories/settings")
def update_memory_settings(
    character_id: int,
    payload: MemorySettingsUpdate,
    user: dict = Depends(get_current_user),
) -> dict:
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="至少修改一个设置")
    try:
        return memory_settings_service.update_settings(
            user["id"], character_id, changes
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch("/api/memories/{memory_id}")
def update_memory(
    memory_id: int,
    payload: MemoryUpdate,
    user: dict = Depends(get_current_user),
) -> dict:
    try:
        return memory_engine.update_memory(
            user["id"], memory_id, payload.model_dump(exclude_unset=True)
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/api/memories/{memory_id}", status_code=204)
def delete_memory(memory_id: int, user: dict = Depends(get_current_user)) -> Response:
    if not memory_engine.delete_memory(user["id"], memory_id):
        raise HTTPException(status_code=404, detail=f"记忆 {memory_id} 不存在")
    return Response(status_code=204)


@router.delete("/api/memories", status_code=204)
def clear_memories(
    character_id: int | None = None, user: dict = Depends(get_current_user)
) -> Response:
    memory_engine.clear_memories(user["id"], character_id)
    return Response(status_code=204)
