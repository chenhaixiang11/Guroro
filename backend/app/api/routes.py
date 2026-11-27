"""接口层：健康检查、角色与工具列表、会话创建。"""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from app.core.styles import STYLE_CONFIG
from app.services import character_service, chat_service, memory_engine, session_service
from app.services.tool_registry import public_tools

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/api/characters")
def list_characters() -> list[dict]:
    return character_service.list_characters()


class CharacterUpdate(BaseModel):
    reply_suffix: str | None = None
    suffix_enabled: bool | None = None


@router.patch("/api/characters/{character_id}")
def update_character(character_id: int, payload: CharacterUpdate) -> dict:
    try:
        return character_service.update_suffix(
            character_id, payload.reply_suffix, payload.suffix_enabled
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/api/tools")
def list_tools() -> dict:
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
def create_session(payload: SessionCreate) -> dict:
    try:
        return session_service.create_session(
            payload.character_id, payload.tool_code, payload.emotion_style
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


@router.get("/api/sessions")
def list_sessions() -> list[dict]:
    return session_service.list_sessions()


@router.get("/api/sessions/{session_id}/messages")
def list_messages(session_id: int) -> list[dict]:
    try:
        return session_service.list_messages(session_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/api/sessions/{session_id}")
def update_session(session_id: int, payload: SessionUpdate) -> dict:
    try:
        return session_service.update_session(
            session_id, payload.tool_code, payload.emotion_style
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/api/sessions/{session_id}", status_code=204)
def delete_session(session_id: int) -> Response:
    try:
        session_service.delete_session(session_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=204)


@router.post("/api/chat")
def chat(payload: ChatRequest) -> dict:
    try:
        return chat_service.send_message(payload.session_id, payload.message)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/api/memories")
def list_memories() -> list[dict]:
    return memory_engine.list_memories()


@router.delete("/api/memories/{memory_id}", status_code=204)
def delete_memory(memory_id: int) -> Response:
    if not memory_engine.delete_memory(memory_id):
        raise HTTPException(status_code=404, detail=f"记忆 {memory_id} 不存在")
    return Response(status_code=204)


@router.delete("/api/memories", status_code=204)
def clear_memories() -> Response:
    memory_engine.clear_memories()
    return Response(status_code=204)
