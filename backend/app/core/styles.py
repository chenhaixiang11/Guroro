"""四种情感风格配置与统一风格层：只改措辞与语气，不改事实与数值。"""

import re

STYLE_CONFIG: dict[str, dict] = {
    "cold": {
        "code": "cold",
        "name": "高冷",
        "address": "你",
        "punctuation": "",
        "follow_up": False,
        "max_chars": 60,
    },
    "gentle": {
        "code": "gentle",
        "name": "温柔",
        "address": "你",
        "punctuation": "~",
        "follow_up": True,
        "max_chars": 200,
    },
    "humorous": {
        "code": "humorous",
        "name": "幽默",
        "address": "你",
        "punctuation": "～",
        "follow_up": False,
        "max_chars": 160,
    },
    "lively": {
        "code": "lively",
        "name": "活泼",
        "address": "你呀",
        "punctuation": "！",
        "follow_up": True,
        "max_chars": 180,
    },
}

_SOFT_WORDS = ("呀", "呢", "哦", "啦", "哟", "嘛", "~", "～")
_EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]")

# 旧版本追加过的风格固定句，仅用于清洗历史消息，不再写入新回复
_STYLE_SUFFIX: dict[str, str] = {
    "gentle": " 还想再聊聊吗？",
    "humorous": " 开个小玩笑，内容可没打折哦～",
    "lively": " 说得我都兴奋起来啦！",
}


def style_suffix(style: str) -> str:
    """风格固定追加句；用于上下文清洗，避免模型模仿复读。"""
    return _STYLE_SUFFIX.get(style, "")


def _strip_questions(text: str) -> str:
    """按句子去掉问句，满足高冷“不追问”。"""
    sentences = re.split(r"(?<=[。！？!?])", text)
    kept = [
        sentence
        for sentence in sentences
        if sentence.strip() and not sentence.strip().endswith(("？", "?"))
    ]
    return "".join(kept).strip() or "嗯。"


def _limit_length(text: str, limit: int) -> str:
    """按句读裁剪到指定长度，尽量不在句子中间截断。"""
    if len(text) <= limit:
        return text
    clipped = text[:limit]
    cut = max(clipped.rfind(mark) for mark in "。！？；，")
    if cut >= limit // 2:
        return clipped[: cut + 1]
    return clipped.rstrip("，、；") + "。"


def apply_style(
    text: str, style: str, *, limit_length: bool = True, english: bool = False
) -> str:
    """纯函数：按风格调整措辞与句长，返回文本中的事实与数值保持不变。

    english=True 表示用户规则要求用英语回答：此时跳过会追加中文语气句、
    中文标点的风格加工，避免破坏语言要求。
    """
    if style not in STYLE_CONFIG:
        raise ValueError(f"情感风格 {style} 不存在")
    result = text.strip()
    if not result:
        return result
    if english:
        return result

    if style == "cold":
        result = _EMOJI.sub("", result)
        for word in _SOFT_WORDS:
            result = result.replace(word, "")
        result = result.replace("！", "。").replace("!", "。")
        result = re.sub(r"\s+", " ", result).strip()
        result = _strip_questions(result)
        if limit_length:
            result = _limit_length(result, STYLE_CONFIG["cold"]["max_chars"])
        if result and result[-1] not in "。！？…":
            result += "。"
        return result

    if style == "gentle":
        return result.replace("！", "。").replace("!", "。")

    if style == "humorous":
        return result

    return result.replace("。", "！")
