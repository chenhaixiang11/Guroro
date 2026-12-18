"""密码哈希与自签 token：PBKDF2-SHA256 + HMAC-SHA256，不依赖第三方库。"""

import base64
import hashlib
import hmac
import json
import secrets
import time

from app.core.config import settings

PBKDF2_ITERATIONS = 600000
SALT_BYTES = 16
TOKEN_TTL_SECONDS = 7 * 24 * 60 * 60


def _secret_key() -> str:
    key = settings.secret_key
    if not key:
        raise RuntimeError("SECRET_KEY 未配置：请在 backend/.env 中设置 SECRET_KEY")
    return key


def hash_password(password: str) -> str:
    """返回 salt_hex$hash_hex；每次调用使用新的随机 salt。"""
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """按存储格式重新计算并做恒定时间比较，格式错误一律视为不匹配。"""
    try:
        salt_hex, hash_hex = stored.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except (AttributeError, ValueError):
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return hmac.compare_digest(digest, expected)


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_token(user_id: int, token_version: int = 0) -> str:
    """payload 为 base64url(JSON)，签名取 HMAC-SHA256 的十六进制。

    token_version 与用户表一致；改密后版本号加一，旧 token 全部失效。
    """
    payload = {
        "user_id": user_id,
        "ver": int(token_version),
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    encoded = _b64encode(raw)
    signature = hmac.new(
        _secret_key().encode("utf-8"), encoded.encode("ascii"), hashlib.sha256
    ).hexdigest()
    return f"{encoded}.{signature}"


def decode_token(token: str) -> dict:
    """校验签名与过期时间，返回 {"user_id": int, "ver": int}；异常统一抛 ValueError。"""
    try:
        encoded, signature = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("token 格式不正确") from exc

    expected = hmac.new(
        _secret_key().encode("utf-8"), encoded.encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise ValueError("token 签名无效")

    try:
        payload = json.loads(_b64decode(encoded))
        user_id = int(payload["user_id"])
        version = int(payload.get("ver", 0))
        exp = int(payload["exp"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("token 内容无效") from exc

    if exp < int(time.time()):
        raise ValueError("token 已过期")
    return {"user_id": user_id, "ver": version}
