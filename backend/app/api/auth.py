"""认证接口：注册、登录、当前用户。密码只存 salt$hash。"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import get_current_user
from app.core.security import create_token, hash_password, verify_password
from app.models.database import connection

router = APIRouter(prefix="/api/auth", tags=["auth"])

USERNAME_MIN, USERNAME_MAX = 3, 20
PASSWORD_MIN, PASSWORD_MAX = 6, 32
NICKNAME_MAX = 20


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean_username(value: str) -> str:
    username = value.strip()
    if not USERNAME_MIN <= len(username) <= USERNAME_MAX:
        raise ValueError(f"用户名长度需在 {USERNAME_MIN}–{USERNAME_MAX} 个字符之间")
    return username


def _clean_password(value: str) -> str:
    if not PASSWORD_MIN <= len(value) <= PASSWORD_MAX:
        raise ValueError(f"密码长度需在 {PASSWORD_MIN}–{PASSWORD_MAX} 个字符之间")
    return value


class RegisterRequest(BaseModel):
    username: str
    password: str
    nickname: str | None = None
    is_admin: bool = False


class LoginRequest(BaseModel):
    username: str
    password: str


class MeUpdate(BaseModel):
    nickname: str | None = None
    current_password: str | None = None
    new_password: str | None = None


def _user_payload(row) -> dict:
    return {
        "id": row["id"],
        "username": row["username"],
        "nickname": row["nickname"],
        "is_admin": bool(row["is_admin"]),
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
    }


@router.post("/register", status_code=201)
def register(payload: RegisterRequest) -> dict:
    try:
        username = _clean_username(payload.username)
        password = _clean_password(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    nickname = (payload.nickname or "").strip() or username
    if len(nickname) > NICKNAME_MAX:
        raise HTTPException(status_code=422, detail=f"昵称不能超过 {NICKNAME_MAX} 个字符")

    now = _now()
    with connection() as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO users (username, password_hash, nickname, is_admin, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    username,
                    hash_password(password),
                    nickname,
                    int(bool(payload.is_admin)),
                    now,
                ),
            )
        except Exception as exc:
            if "UNIQUE" in str(exc):
                raise HTTPException(status_code=409, detail="用户名已存在") from exc
            raise
        row = conn.execute(
            "SELECT id, username, nickname, is_admin, created_at, last_login_at "
            "FROM users WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()

    return _user_payload(row)


@router.post("/login")
def login(payload: LoginRequest) -> dict:
    username = payload.username.strip()
    with connection() as conn:
        row = conn.execute(
            "SELECT id, username, nickname, is_admin, token_version, password_hash "
            "FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if row is None or not verify_password(payload.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        conn.execute(
            "UPDATE users SET last_login_at = ? WHERE id = ?",
            (_now(), row["id"]),
        )

    return {
        "token": create_token(row["id"], row["token_version"]),
        "user": {
            "id": row["id"],
            "username": row["username"],
            "nickname": row["nickname"],
            "is_admin": bool(row["is_admin"]),
        },
    }


@router.get("/me")
def me(user: dict = Depends(get_current_user)) -> dict:
    return user


@router.patch("/me")
def update_me(payload: MeUpdate, user: dict = Depends(get_current_user)) -> dict:
    """修改本人昵称或密码；改密必须提供原密码。"""
    nickname = (payload.nickname or "").strip()
    if len(nickname) > NICKNAME_MAX:
        raise HTTPException(status_code=422, detail=f"昵称不能超过 {NICKNAME_MAX} 个字符")

    wants_password = bool(payload.current_password) or bool(payload.new_password)
    if wants_password:
        if not payload.current_password or not payload.new_password:
            raise HTTPException(
                status_code=422, detail="修改密码需同时提供原密码与新密码"
            )
        try:
            _clean_password(payload.new_password)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    if not nickname and not wants_password:
        raise HTTPException(status_code=422, detail="至少传入一个要修改的字段")

    changes: dict = {}
    if nickname:
        changes["nickname"] = nickname

    with connection() as conn:
        row = conn.execute(
            "SELECT id, username, nickname, is_admin, token_version, password_hash, "
            "created_at, last_login_at FROM users WHERE id = ?",
            (user["id"],),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="用户不存在")
        if wants_password:
            if not verify_password(payload.current_password or "", row["password_hash"]):
                raise HTTPException(status_code=401, detail="原密码错误")
            changes["password_hash"] = hash_password(payload.new_password or "")
            # 版本号加一：其他设备上的旧 token 立即失效
            changes["token_version"] = int(row["token_version"]) + 1
        assignments = ", ".join(f"{column} = ?" for column in changes)
        conn.execute(
            f"UPDATE users SET {assignments} WHERE id = ?",
            (*changes.values(), user["id"]),
        )
        updated = conn.execute(
            "SELECT id, username, nickname, is_admin, token_version, created_at, last_login_at "
            "FROM users WHERE id = ?",
            (user["id"],),
        ).fetchone()

    result = _user_payload(updated)
    if wants_password:
        # 当前会话换发新 token，旧 token 全部失效
        result["token"] = create_token(updated["id"], updated["token_version"])
    return result
