"""Bearer token 鉴权依赖：业务接口通过它拿当前用户。"""

from fastapi import Header, HTTPException

from app.core.security import decode_token
from app.models.database import connection


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    """解析 Authorization: Bearer <token>，失败统一返回 401。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录或缺少 token")

    try:
        payload = decode_token(authorization[7:].strip())
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    with connection() as conn:
        row = conn.execute(
            "SELECT id, username, nickname, is_admin, token_version, created_at, last_login_at "
            "FROM users WHERE id = ?",
            (payload["user_id"],),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="用户不存在")
    if int(row["token_version"]) != payload["ver"]:
        raise HTTPException(status_code=401, detail="登录状态已失效，请重新登录")
    user = dict(row)
    user.pop("token_version", None)
    user["is_admin"] = bool(user["is_admin"])
    return user
