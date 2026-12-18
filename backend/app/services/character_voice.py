"""角色回复口癖与重复文本清理。"""

import re

from app.core.styles import STYLE_CONFIG, style_suffix

_SENTENCE_SPLIT = re.compile(r"(?<=[。！？!?…\n])")
_NORMALIZE = re.compile(r"[\s。！？!?…~～，,、；;：:]+")
# 短句重复（如“加油！加油！”）多半是强调，不做折叠
MIN_DUPLICATE_CHARS = 6


def _normalize(part: str) -> str:
    return _NORMALIZE.sub("", part)


def dedupe_repetition(text: str) -> str:
    """折叠连续重复的句子与重复段落，保留第一次出现。"""
    parts = [part for part in _SENTENCE_SPLIT.split(text) if part.strip()]
    if len(parts) < 2:
        return text

    result: list[str] = []
    for part in parts:
        normalized = _normalize(part)
        if (
            len(normalized) >= MIN_DUPLICATE_CHARS
            and result
            and _normalize(result[-1]) == normalized
        ):
            continue
        result.append(part)

    # 处理“两句一循环”这类重复，如 A B A B A B
    changed = True
    while changed:
        changed = False
        for size in (3, 2, 1):
            if len(result) < size * 2:
                continue
            tail = [_normalize(item) for item in result[-size:]]
            previous = [_normalize(item) for item in result[-size * 2 : -size]]
            if (
                tail == previous
                and all(len(item) >= MIN_DUPLICATE_CHARS for item in tail)
            ):
                del result[-size:]
                changed = True
                break

    return "".join(result).strip()


def strip_voice(text: str, suffix: str | None) -> str:
    """从历史回复中剥掉风格固定句与角色尾音，避免污染模型上下文。"""
    result = text
    for style in STYLE_CONFIG:
        phrase = style_suffix(style)
        if phrase:
            result = result.replace(phrase, "")
    suffix = (suffix or "").strip()
    if suffix:
        result = result.replace(suffix, "")
    result = re.sub(r"[ \t]{2,}", " ", result)
    return result.strip()


def with_reply_suffix(
    text: str, suffix: str | None, enabled: bool = True
) -> str:
    """在助手回复末尾追加角色口癖；关闭、为空或已存在时不追加。"""
    suffix = (suffix or "").strip()
    body = text.rstrip()
    if not enabled or not suffix or body.endswith(suffix):
        return body
    return f"{body} {suffix}"
