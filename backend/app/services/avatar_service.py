"""角色头像存储：解析 Base64 Data URL、校验格式与大小、读取与删除文件。"""

import base64
import binascii
import re
import time
from pathlib import Path

from app.core.config import BACKEND_DIR

AVATAR_DIR = BACKEND_DIR / "data" / "avatars"
MAX_AVATAR_BYTES = 2 * 1024 * 1024

_DATA_URL = re.compile(r"^data:image/(png|jpe?g|webp);base64,(.+)$", re.IGNORECASE | re.DOTALL)
_EXTENSIONS = {"png": "png", "jpeg": "jpg", "jpg": "jpg", "webp": "webp"}
_MEDIA_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


class AvatarTooLarge(ValueError):
    """头像超过大小限制（对应 413）。"""


class AvatarFormatError(ValueError):
    """头像格式不支持（对应 415）。"""


def _matches_signature(raw: bytes, kind: str) -> bool:
    if kind == "png":
        return raw.startswith(b"\x89PNG\r\n\x1a\n")
    if kind == "jpg":
        return raw.startswith(b"\xff\xd8\xff")
    return len(raw) > 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"


def save_avatar(character_id: int, data_url: str) -> str:
    """把 Data URL 保存为文件，返回文件名。"""
    match = _DATA_URL.match(data_url.strip())
    if not match:
        raise AvatarFormatError("头像需为 png/jpeg/webp 的 Base64 Data URL")
    kind = _EXTENSIONS[match.group(1).lower()]
    try:
        raw = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AvatarFormatError("头像 Base64 内容无效") from exc
    if len(raw) > MAX_AVATAR_BYTES:
        raise AvatarTooLarge("头像不能超过 2MB")
    if not _matches_signature(raw, kind):
        raise AvatarFormatError("头像文件内容与声明的格式不一致")

    AVATAR_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{character_id}_{int(time.time() * 1000)}.{kind}"
    (AVATAR_DIR / filename).write_bytes(raw)
    return filename


def avatar_file(filename: str) -> tuple[Path, str]:
    """返回头像文件路径与媒体类型；文件名非法或不存在时抛 LookupError。"""
    safe_name = Path(filename).name
    path = AVATAR_DIR / safe_name
    if not safe_name or not path.is_file():
        raise LookupError("头像不存在")
    return path, _MEDIA_TYPES.get(path.suffix.lstrip("."), "application/octet-stream")


def delete_avatar(filename: str) -> None:
    """删除头像文件，文件不存在时忽略。"""
    if not filename:
        return
    path = AVATAR_DIR / Path(filename).name
    if path.is_file():
        path.unlink()
